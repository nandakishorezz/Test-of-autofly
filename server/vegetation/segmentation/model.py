"""
Fast-SCNN Architecture.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

class ConvBNReLU(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size=3, stride=1, padding=1, groups=1):
        super().__init__()
        self.conv = nn.Conv2d(in_channels, out_channels, kernel_size, stride, padding, groups=groups, bias=False)
        self.bn = nn.BatchNorm2d(out_channels)
        self.relu = nn.ReLU(inplace=True)

    def forward(self, x):
        return self.relu(self.bn(self.conv(x)))

class InvertedResidual(nn.Module):
    def __init__(self, in_channels, out_channels, stride, expand_ratio):
        super().__init__()
        self.stride = stride
        hidden_dim = in_channels * expand_ratio
        self.use_res_connect = self.stride == 1 and in_channels == out_channels

        layers = []
        if expand_ratio != 1:
            layers.append(ConvBNReLU(in_channels, hidden_dim, kernel_size=1, padding=0))
        layers.extend([
            ConvBNReLU(hidden_dim, hidden_dim, stride=stride, groups=hidden_dim),
            nn.Conv2d(hidden_dim, out_channels, 1, 1, 0, bias=False),
            nn.BatchNorm2d(out_channels)
        ])
        self.conv = nn.Sequential(*layers)

    def forward(self, x):
        if self.use_res_connect:
            return x + self.conv(x)
        return self.conv(x)

class LearningToDownsample(nn.Module):
    def __init__(self, in_channels=3):
        super().__init__()
        self.conv = ConvBNReLU(in_channels, 32, kernel_size=3, stride=2, padding=1)
        self.dsconv1 = nn.Sequential(
            ConvBNReLU(32, 32, stride=2, groups=32),
            ConvBNReLU(32, 48, kernel_size=1, padding=0)
        )
        self.dsconv2 = nn.Sequential(
            ConvBNReLU(48, 48, stride=2, groups=48),
            ConvBNReLU(48, 64, kernel_size=1, padding=0)
        )

    def forward(self, x):
        x = self.conv(x)
        x = self.dsconv1(x)
        x = self.dsconv2(x)
        return x

class PyramidPooling(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.pool1 = nn.AdaptiveAvgPool2d(1)
        self.pool2 = nn.AdaptiveAvgPool2d(2)
        self.pool3 = nn.AdaptiveAvgPool2d(3)
        self.pool4 = nn.AdaptiveAvgPool2d(6)

        out_c = int(in_channels / 4)
        self.conv1 = ConvBNReLU(in_channels, out_c, kernel_size=1, padding=0)
        self.conv2 = ConvBNReLU(in_channels, out_c, kernel_size=1, padding=0)
        self.conv3 = ConvBNReLU(in_channels, out_c, kernel_size=1, padding=0)
        self.conv4 = ConvBNReLU(in_channels, out_c, kernel_size=1, padding=0)

        self.out_conv = ConvBNReLU(in_channels + out_c * 4, out_channels, kernel_size=1, padding=0)

    def forward(self, x):
        h, w = x.shape[2:]
        feat1 = F.interpolate(self.conv1(self.pool1(x)), (h, w), mode='bilinear', align_corners=False)
        feat2 = F.interpolate(self.conv2(self.pool2(x)), (h, w), mode='bilinear', align_corners=False)
        feat3 = F.interpolate(self.conv3(self.pool3(x)), (h, w), mode='bilinear', align_corners=False)
        feat4 = F.interpolate(self.conv4(self.pool4(x)), (h, w), mode='bilinear', align_corners=False)
        x = torch.cat((x, feat1, feat2, feat3, feat4), 1)
        return self.out_conv(x)

class GlobalFeatureExtractor(nn.Module):
    def __init__(self, in_channels=64):
        super().__init__()
        self.bottleneck1 = self._make_layer(InvertedResidual, in_channels, 64, 3, stride=2, expand_ratio=6)
        self.bottleneck2 = self._make_layer(InvertedResidual, 64, 96, 3, stride=2, expand_ratio=6)
        self.bottleneck3 = self._make_layer(InvertedResidual, 96, 128, 3, stride=1, expand_ratio=6)
        self.ppm = PyramidPooling(128, 128)

    def _make_layer(self, block, in_channels, out_channels, blocks, stride, expand_ratio):
        layers = []
        layers.append(block(in_channels, out_channels, stride, expand_ratio))
        for _ in range(1, blocks):
            layers.append(block(out_channels, out_channels, 1, expand_ratio))
        return nn.Sequential(*layers)

    def forward(self, x):
        x = self.bottleneck1(x)
        x = self.bottleneck2(x)
        x = self.bottleneck3(x)
        x = self.ppm(x)
        return x

class FeatureFusion(nn.Module):
    def __init__(self, higher_in_channels, lower_in_channels, out_channels):
        super().__init__()
        self.dwconv = ConvBNReLU(lower_in_channels, out_channels, kernel_size=3, padding=1, groups=lower_in_channels)
        self.conv_lower = nn.Conv2d(out_channels, out_channels, 1, bias=False)
        self.bn_lower = nn.BatchNorm2d(out_channels)
        
        self.conv_higher = nn.Conv2d(higher_in_channels, out_channels, 1, bias=False)
        self.bn_higher = nn.BatchNorm2d(out_channels)
        
        self.relu = nn.ReLU(inplace=True)

    def forward(self, higher_res, lower_res):
        lower_res = self.dwconv(lower_res)
        lower_res = self.bn_lower(self.conv_lower(lower_res))
        
        higher_res = self.bn_higher(self.conv_higher(higher_res))
        higher_res = F.interpolate(higher_res, size=lower_res.shape[2:], mode='bilinear', align_corners=False)
        
        return self.relu(lower_res + higher_res)

class Classifier(nn.Module):
    def __init__(self, in_channels, num_classes):
        super().__init__()
        self.dsconv1 = nn.Sequential(
            ConvBNReLU(in_channels, in_channels, stride=1, groups=in_channels),
            ConvBNReLU(in_channels, in_channels, kernel_size=1, padding=0)
        )
        self.dsconv2 = nn.Sequential(
            ConvBNReLU(in_channels, in_channels, stride=1, groups=in_channels),
            ConvBNReLU(in_channels, in_channels, kernel_size=1, padding=0)
        )
        self.dropout = nn.Dropout(0.1)
        self.conv = nn.Conv2d(in_channels, num_classes, 1)

    def forward(self, x):
        x = self.dsconv1(x)
        x = self.dsconv2(x)
        x = self.dropout(x)
        return self.conv(x)

class FastSCNN(nn.Module):
    def __init__(self, num_classes=3, in_channels=3):
        super().__init__()
        self.learning_to_downsample = LearningToDownsample(in_channels)
        self.global_feature_extractor = GlobalFeatureExtractor(64)
        self.feature_fusion = FeatureFusion(128, 64, 128)
        self.classifier = Classifier(128, num_classes)

    def forward(self, x):
        h, w = x.shape[2:]
        lower_res = self.learning_to_downsample(x)
        higher_res = self.global_feature_extractor(lower_res)
        fusion = self.feature_fusion(higher_res, lower_res)
        out = self.classifier(fusion)
        out = F.interpolate(out, size=(h, w), mode='bilinear', align_corners=False)
        return out
