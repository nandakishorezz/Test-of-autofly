import { useState, useRef, useEffect } from 'react';
import { Maximize2, Minimize2, UploadCloud, Crosshair } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { uploadDebugVideo, processDebugFrame, fetchDebugPixel, runGpsValidation, fetchInspectionTargets, getDebugImageUrl } from '@/services/debug-service';

// --- Types ---
interface DebugConfig {
  MORPH_OPEN_KERNEL_SIZE: number;
  MORPH_CLOSE_KERNEL_SIZE: number;
  MORPH_OPEN_ITERATIONS: number;
  MORPH_CLOSE_ITERATIONS: number;
  REGION_MIN_PIXEL_COUNT: number;
  REGION_MAX_PIXEL_COUNT: number;
  REGION_BORDER_MARGIN_PX: number;
  REGION_MAX_AREA_FRACTION: number;
  REGION_MIN_CIRCULARITY: number;
  VARI_THRESHOLD: number;
  VARI_OTSU_SCALE: number;
}

interface PixelData {
  rgb: { r: number; g: number; b: number };
  segmentation: { class: number; confidence_pct: number };
  vari: number;
  threshold: string;
  morphology: string;
  region_id: string | null;
}

const GPSRadarPanel = ({ target, isExpanded, toggleExpand }: any) => {
  if (!target) return null;
  const { confidence_ellipse } = target;
  
  return (
    <div className={`relative flex flex-col bg-panel border border-border/50 rounded overflow-hidden ${isExpanded ? 'col-span-full row-span-full z-10' : ''}`}>
      <div className="flex items-center justify-between px-3 py-1 bg-surface border-b border-border/50">
        <span className="text-xs font-medium text-text">8. GPS Radar</span>
        <button onClick={toggleExpand} className="p-1 hover:bg-hover rounded text-text-muted hover:text-text">
          {isExpanded ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
        </button>
      </div>
      <div className="relative flex-1 bg-black overflow-hidden flex items-center justify-center p-4">
        {/* Radar Visualization */}
        <div className="relative w-64 h-64 border-2 border-accent-500/30 rounded-full flex items-center justify-center">
          <div className="absolute w-full h-px bg-accent-500/20" />
          <div className="absolute h-full w-px bg-accent-500/20" />
          {/* Drone (Center) */}
          <div className="absolute w-3 h-3 bg-white rounded-full z-10" />
          
          {/* Target Projection (Mock visual representation) */}
          <div className="absolute w-full h-full transform" style={{rotate: `${confidence_ellipse?.angle_deg || 0}deg`}}>
            <div className="absolute top-1/4 left-1/2 w-4 h-4 bg-red-500 rounded-full transform -translate-x-1/2 -translate-y-1/2 z-20 shadow-[0_0_10px_red]" />
            <div 
              className="absolute top-1/4 left-1/2 border border-red-500/50 rounded-full transform -translate-x-1/2 -translate-y-1/2"
              style={{
                width: `${Math.max(20, (confidence_ellipse?.minor_axis_m || 0) * 10)}px`,
                height: `${Math.max(20, (confidence_ellipse?.major_axis_m || 0) * 10)}px`
              }}
            />
            {/* Camera Ray */}
            <div className="absolute top-1/2 left-1/2 h-1/4 w-px bg-yellow-400 transform -translate-x-1/2 -translate-y-full origin-bottom" />
          </div>
          
          {/* Info Overlay */}
          <div className="absolute top-2 left-2 text-xs text-green-400">
            N
          </div>
          <div className="absolute bottom-2 right-2 text-xs text-text-muted bg-black/50 p-1 rounded">
            Stability: {confidence_ellipse?.major_axis_m || 0}m
          </div>
        </div>
      </div>
    </div>
  );
};

// --- Components ---
const PipelinePanel = ({ title, stage, sessionId, frameNum, onPixelClick, isExpanded, toggleExpand }: any) => {
  const imageUrl = sessionId ? `${getDebugImageUrl(sessionId, frameNum, stage)}?t=${Date.now()}` : '';

  const handleClick = (e: React.MouseEvent<HTMLImageElement>) => {
    if (!sessionId) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = Math.round(e.nativeEvent.offsetX * (e.currentTarget.naturalWidth / rect.width));
    const y = Math.round(e.nativeEvent.offsetY * (e.currentTarget.naturalHeight / rect.height));
    onPixelClick(x, y);
  };

  return (
    <div className={`relative flex flex-col bg-panel border border-border/50 rounded overflow-hidden ${isExpanded ? 'col-span-full row-span-full z-10' : ''}`}>
      <div className="flex items-center justify-between px-3 py-1 bg-surface border-b border-border/50">
        <span className="text-xs font-medium text-text">{title}</span>
        <button onClick={toggleExpand} className="p-1 hover:bg-hover rounded text-text-muted hover:text-text">
          {isExpanded ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
        </button>
      </div>
      <div className="relative flex-1 bg-black overflow-hidden flex items-center justify-center group">
        {imageUrl ? (
          <img 
            src={imageUrl} 
            alt={title}
            onClick={handleClick}
            className="w-full h-full object-contain cursor-crosshair"
          />
        ) : (
          <span className="text-text-muted text-xs">No Data</span>
        )}
      </div>
    </div>
  );
};

export const DebugInspector = () => {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [totalFrames, setTotalFrames] = useState(0);
  const [frameNum, setFrameNum] = useState(0);
  const [expandedPanel, setExpandedPanel] = useState<string | null>(null);
  
  const [config, setConfig] = useState<DebugConfig>({
    MORPH_OPEN_KERNEL_SIZE: 5,
    MORPH_CLOSE_KERNEL_SIZE: 5,
    MORPH_OPEN_ITERATIONS: 1,
    MORPH_CLOSE_ITERATIONS: 1,
    REGION_MIN_PIXEL_COUNT: 50,
    REGION_MAX_PIXEL_COUNT: 0,
    REGION_BORDER_MARGIN_PX: 10,
    REGION_MAX_AREA_FRACTION: 0.5,
    REGION_MIN_CIRCULARITY: 0.05,
    VARI_THRESHOLD: 0.0,
    VARI_OTSU_SCALE: 1.0
  });

  const [stats, setStats] = useState<any>(null);
  const [pixelData, setPixelData] = useState<PixelData | null>(null);
  const [pixelCoords, setPixelCoords] = useState<{x: number, y: number} | null>(null);
  const [gpsTargets, setGpsTargets] = useState<any[]>([]);
  const [isGpsMode, setIsGpsMode] = useState(false);
  const [validationRunning, setValidationRunning] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files || e.target.files.length === 0) return;
    const formData = new FormData();
    formData.append('video', e.target.files[0]);
    
    try {
      const data = await uploadDebugVideo(e.target.files[0])
      setSessionId(data.session_id);
      setTotalFrames(data.total_frames);
      setFrameNum(0);
    } catch (err) {
      console.error(err);
    }
  };

  const processFrame = async () => {
    if (!sessionId) return;
    try {
      const data = await processDebugFrame(sessionId, frameNum, config)
      setStats(data);
      if (pixelCoords) {
        fetchPixelData(pixelCoords.x, pixelCoords.y);
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    processFrame();
  }, [sessionId, frameNum]); // process when frame changes

  const fetchPixelData = async (x: number, y: number) => {
    if (!sessionId) return;
    setPixelCoords({x, y});
    try {
      const data = await fetchDebugPixel(sessionId, frameNum, x, y);
      setPixelData(data);
    } catch (err) {
      console.error(err);
    }
  };

  const handleConfigChange = (key: keyof DebugConfig, val: number) => {
    setConfig(prev => ({ ...prev, [key]: val }));
  };

  const handleRunGpsValidation = async () => {
    if (!sessionId) return;
    setValidationRunning(true);
    try {
      await runGpsValidation(sessionId, config);
      
      // Fetch targets json
      const targets = await fetchInspectionTargets(sessionId);
      if (targets) {
         setGpsTargets(targets);
      }
      setIsGpsMode(true);
    } catch (err) {
      console.error(err);
    } finally {
      setValidationRunning(false);
    }
  };

  return (
    <div className="flex h-full w-full bg-canvas text-text text-sm">
      {/* Sidebar Controls */}
      <div className="w-80 flex flex-col border-r border-border/50 bg-panel overflow-y-auto">
        <div className="p-4 border-b border-border/50">
          <h2 className="font-semibold text-accent-500 mb-4">Pipeline Inspector</h2>
          <Button onClick={() => fileInputRef.current?.click()} className="w-full flex gap-2">
            <UploadCloud size={16} /> Upload Video
          </Button>
          <input type="file" ref={fileInputRef} hidden accept="video/mp4" onChange={handleUpload} />
          
          <div className="mt-4">
            <label className="text-xs text-text-muted">Frame Control</label>
            <input 
              type="range" 
              min="0" 
              max={totalFrames > 0 ? totalFrames - 1 : 0} 
              value={frameNum} 
              onChange={e => setFrameNum(parseInt(e.target.value))}
              className="w-full mt-2"
            />
            <div className="flex justify-between text-xs text-text-muted mt-1">
              <span>0</span>
              <span>Frame {frameNum} / {totalFrames}</span>
            </div>
          </div>
        </div>

        <div className="p-4 space-y-6">
          {/* Tuning Sliders */}
          <div>
            <h3 className="text-xs font-semibold uppercase text-text-muted mb-3">Morphology</h3>
            <div className="space-y-3">
              <label className="flex flex-col text-xs">
                Open Kernel Size ({config.MORPH_OPEN_KERNEL_SIZE})
                <input type="range" min="1" max="15" step="2" value={config.MORPH_OPEN_KERNEL_SIZE} onChange={e => handleConfigChange('MORPH_OPEN_KERNEL_SIZE', parseInt(e.target.value))} />
              </label>
              <label className="flex flex-col text-xs">
                Close Kernel Size ({config.MORPH_CLOSE_KERNEL_SIZE})
                <input type="range" min="1" max="15" step="2" value={config.MORPH_CLOSE_KERNEL_SIZE} onChange={e => handleConfigChange('MORPH_CLOSE_KERNEL_SIZE', parseInt(e.target.value))} />
              </label>
            </div>
          </div>
          
          <div>
            <h3 className="text-xs font-semibold uppercase text-text-muted mb-3">Region Extraction</h3>
            <div className="space-y-3">
              <label className="flex flex-col text-xs">
                Min Pixel Count ({config.REGION_MIN_PIXEL_COUNT})
                <input type="range" min="10" max="500" step="10" value={config.REGION_MIN_PIXEL_COUNT} onChange={e => handleConfigChange('REGION_MIN_PIXEL_COUNT', parseInt(e.target.value))} />
              </label>
            </div>
          </div>
          
          <div>
            <h3 className="text-xs font-semibold uppercase text-text-muted mb-3">Validation</h3>
            <Button 
              variant={isGpsMode ? "default" : "outline"} 
              onClick={handleRunGpsValidation} 
              className="w-full text-xs"
              disabled={!sessionId || validationRunning}
            >
              {validationRunning ? 'Running Validation...' : 'Run GPS Validation'}
            </Button>
          </div>
          
          <Button variant="outline" onClick={processFrame} className="w-full text-xs">Apply Settings</Button>
        </div>
      </div>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        
        {/* Panels Grid */}
        <div className="flex-1 p-2 grid grid-cols-4 grid-rows-2 gap-2 overflow-hidden bg-black/20">
          <PipelinePanel title="1. Original RGB" stage="original" sessionId={sessionId} frameNum={frameNum} onPixelClick={fetchPixelData} isExpanded={expandedPanel==='original'} toggleExpand={() => setExpandedPanel(p => p === 'original' ? null : 'original')} />
          <PipelinePanel title="2. FastSCNN Segmentation" stage="segmentation" sessionId={sessionId} frameNum={frameNum} onPixelClick={fetchPixelData} isExpanded={expandedPanel==='segmentation'} toggleExpand={() => setExpandedPanel(p => p === 'segmentation' ? null : 'segmentation')} />
          <PipelinePanel title="3. Probability Heatmap" stage="probability" sessionId={sessionId} frameNum={frameNum} onPixelClick={fetchPixelData} isExpanded={expandedPanel==='probability'} toggleExpand={() => setExpandedPanel(p => p === 'probability' ? null : 'probability')} />
          <PipelinePanel title="4. Vegetation Mask" stage="mask" sessionId={sessionId} frameNum={frameNum} onPixelClick={fetchPixelData} isExpanded={expandedPanel==='mask'} toggleExpand={() => setExpandedPanel(p => p === 'mask' ? null : 'mask')} />
          <PipelinePanel title="5. Masked RGB" stage="masked_rgb" sessionId={sessionId} frameNum={frameNum} onPixelClick={fetchPixelData} isExpanded={expandedPanel==='masked_rgb'} toggleExpand={() => setExpandedPanel(p => p === 'masked_rgb' ? null : 'masked_rgb')} />
          <PipelinePanel title="6. VARI Heatmap" stage="vari" sessionId={sessionId} frameNum={frameNum} onPixelClick={fetchPixelData} isExpanded={expandedPanel==='vari'} toggleExpand={() => setExpandedPanel(p => p === 'vari' ? null : 'vari')} />
          <PipelinePanel title="7. Final Regions" stage="regions" sessionId={sessionId} frameNum={frameNum} onPixelClick={fetchPixelData} isExpanded={expandedPanel==='regions'} toggleExpand={() => setExpandedPanel(p => p === 'regions' ? null : 'regions')} />
          {isGpsMode && gpsTargets.length > 0 && (
             <GPSRadarPanel target={gpsTargets[0]} isExpanded={expandedPanel==='radar'} toggleExpand={() => setExpandedPanel(p => p === 'radar' ? null : 'radar')} />
          )}
        </div>
      </div>

      {/* Right Sidebar (Inspectors) */}
      <div className="w-72 flex flex-col border-l border-border/50 bg-panel overflow-y-auto">
        <div className="p-4 border-b border-border/50">
          <h3 className="font-semibold flex items-center gap-2"><Crosshair size={16} /> Pixel Inspector</h3>
          {pixelData ? (
            <div className="mt-4 space-y-3 text-xs">
              <div className="p-2 bg-surface rounded border border-border/50">
                <div className="text-text-muted mb-1">Coordinates</div>
                <div>X: {pixelCoords?.x} | Y: {pixelCoords?.y}</div>
              </div>
              <div className="p-2 bg-surface rounded border border-border/50">
                <div className="text-text-muted mb-1">Original RGB</div>
                <div>R: {pixelData.rgb.r} | G: {pixelData.rgb.g} | B: {pixelData.rgb.b}</div>
              </div>
              <div className="p-2 bg-surface rounded border border-border/50">
                <div className="text-text-muted mb-1">FastSCNN</div>
                <div>Class: {pixelData.segmentation.class === 1 ? 'Vegetation' : 'Background'}</div>
                <div>Confidence: {pixelData.segmentation.confidence_pct}%</div>
              </div>
              <div className="p-2 bg-surface rounded border border-border/50">
                <div className="text-text-muted mb-1">Stress (VARI)</div>
                <div>Score: {pixelData.vari}</div>
              </div>
              <div className="p-2 bg-surface rounded border border-border/50">
                <div className="text-text-muted mb-1">Pipeline State</div>
                <div>Threshold: {pixelData.threshold}</div>
                <div>Morphology: {pixelData.morphology}</div>
              </div>
              {pixelData.region_id && (
                <div className="p-2 bg-accent-500/10 text-accent-400 rounded border border-accent-500/20">
                  <div className="font-medium mb-1">Region ID</div>
                  <div>{pixelData.region_id.split('-')[0]}</div>
                </div>
              )}
            </div>
          ) : (
            <div className="mt-4 text-xs text-text-muted">Click anywhere on an image to inspect a pixel.</div>
          )}
        </div>

        <div className="p-4">
          <h3 className="font-semibold mb-4">Live Statistics</h3>
          {stats ? (
            <div className="space-y-2 text-xs">
              <div className="flex justify-between"><span>Vegetation</span><span>{stats.vegetation_pct}%</span></div>
              <div className="flex justify-between"><span>Background</span><span>{stats.background_pct}%</span></div>
              <div className="flex justify-between"><span>Mean VARI</span><span>{stats.mean_vari}</span></div>
              <div className="flex justify-between"><span>Regions Found</span><span>{stats.accepted_regions}</span></div>
              <div className="mt-4 pt-4 border-t border-border/50 space-y-1 text-text-muted">
                <div className="flex justify-between"><span>Total Time</span><span>{stats.times.total_ms.toFixed(1)}ms</span></div>
                <div className="flex justify-between"><span>Segmentation</span><span>{stats.times.segmentation_ms.toFixed(1)}ms</span></div>
                <div className="flex justify-between"><span>VARI Calc</span><span>{stats.times.vari_ms.toFixed(1)}ms</span></div>
                <div className="flex justify-between"><span>Threshold</span><span>{stats.times.threshold_ms.toFixed(1)}ms</span></div>
                <div className="flex justify-between"><span>Morphology</span><span>{stats.times.morphology_ms.toFixed(1)}ms</span></div>
                <div className="flex justify-between"><span>Extraction</span><span>{stats.times.extraction_ms.toFixed(1)}ms</span></div>
              </div>
            </div>
          ) : (
            <div className="text-xs text-text-muted">Upload a video to see statistics.</div>
          )}
        </div>
      </div>
    </div>
  );
};
