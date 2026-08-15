// @ts-nocheck
import { useEffect, useState } from 'react';
import { useMap } from 'react-map-gl/maplibre';
import { fetchAssets } from '@/services/asset-service';

export const MissionTargetsLayer = () => {
  const { current: map } = useMap();
  const [assets, setAssets] = useState<any[]>([]);

  useEffect(() => {
    fetchAssets()
      .then(d => setAssets(d.assets || []))
      .catch(e => console.error(e));
  }, []);

  useEffect(() => {
    if (!map || assets.length === 0) return;

    const features = assets.map(asset => {
      const isMissionTarget = !!asset.mission_target;
      const priority = isMissionTarget ? asset.mission_target.priority : 0;
      
      let color = '#888888'; // Default grey for IGNORE or ARCHIVED
      if (['NEW', 'ACTIVE', 'UNDER_MONITORING'].includes(asset.status)) {
        if (priority >= 75) color = '#ff0000'; // Critical
        else if (priority >= 50) color = '#ff6600'; // High
        else if (priority >= 25) color = '#ffff00'; // Medium
      } else if (asset.status === 'RECOVERING') {
        color = '#00ff00';
      }

      return {
        type: 'Feature',
        properties: {
          id: asset.asset_id,
          status: asset.status,
          priority: priority,
          color: color,
          observations: asset.observations.length,
          mode: isMissionTarget ? asset.mission_target.inspection_mode : 'N/A'
        },
        geometry: {
          type: 'Point',
          coordinates: [asset.lon, asset.lat]
        }
      };
    });

    if (map.getSource('mission-assets')) {
      map.getSource('mission-assets').setData({
        type: 'FeatureCollection',
        features: features
      });
    } else {
      map.addSource('mission-assets', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: features }
      });
      
      map.addLayer({
        id: 'mission-assets-points',
        type: 'circle',
        source: 'mission-assets',
        paint: {
          'circle-radius': 6,
          'circle-color': ['get', 'color'],
          'circle-stroke-width': 2,
          'circle-stroke-color': '#ffffff'
        }
      });
      
      // Hover popup interaction could go here
    }

    return () => {
      // Cleanup if needed
    };
  }, [map, assets]);

  return null;
};
