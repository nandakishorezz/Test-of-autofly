// @ts-nocheck
import { useEffect } from 'react';
import { useMap } from 'react-map-gl/maplibre';

export const GPSValidationLayer = ({ validationData }) => {
  const { current: map } = useMap();

  useEffect(() => {
    if (!map || !validationData || validationData.length === 0) return;

    // 1. Add Drone Path Line
    const dronePoints = validationData.map(v => v.observations.map(obs => [obs.drone_gps.lon, obs.drone_gps.lat])).flat();
    if (dronePoints.length > 0) {
      if (map.getSource('drone-path')) {
        map.getSource('drone-path').setData({
          type: 'Feature',
          geometry: { type: 'LineString', coordinates: dronePoints }
        });
      } else {
        map.addSource('drone-path', {
          type: 'geojson',
          data: { type: 'Feature', geometry: { type: 'LineString', coordinates: dronePoints } }
        });
        map.addLayer({
          id: 'drone-path-line',
          type: 'line',
          source: 'drone-path',
          paint: {
            'line-color': '#888888',
            'line-width': 2,
            'line-dasharray': [2, 2]
          }
        });
      }
    }

    // 2. Add Target Points and Ellipses
    const targetFeatures = validationData.map(v => {
      const target = v.final_target;
      return {
        type: 'Feature',
        properties: {
          id: target.target_id,
          severity: target.severity,
          major_axis: target.confidence_ellipse.major_axis_m,
          minor_axis: target.confidence_ellipse.minor_axis_m,
          angle: target.confidence_ellipse.angle_deg
        },
        geometry: {
          type: 'Point',
          coordinates: [target.final_gps.lon, target.final_gps.lat]
        }
      };
    });

    if (map.getSource('validation-targets')) {
      map.getSource('validation-targets').setData({
        type: 'FeatureCollection',
        features: targetFeatures
      });
    } else {
      map.addSource('validation-targets', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: targetFeatures }
      });
      
      // Draw Ellipses (approximate using circle with pitch/bearing, though MapLibre circle doesn't support elliptical scaling easily, we can use a circle representing major axis for stability visualization)
      map.addLayer({
        id: 'target-ellipses',
        type: 'circle',
        source: 'validation-targets',
        paint: {
          'circle-radius': [
            'interpolate', ['linear'], ['zoom'],
            15, ['*', ['get', 'major_axis'], 1],
            20, ['*', ['get', 'major_axis'], 10]
          ],
          'circle-color': 'rgba(255, 0, 0, 0.2)',
          'circle-stroke-width': 1,
          'circle-stroke-color': '#ff0000'
        }
      });
      
      // Draw Center Point
      map.addLayer({
        id: 'target-points',
        type: 'circle',
        source: 'validation-targets',
        paint: {
          'circle-radius': 4,
          'circle-color': [
            'match', ['get', 'severity'],
            'Critical', '#ff0000',
            'High', '#ff6600',
            'Moderate', '#ffff00',
            '#00ff00' // Low
          ],
          'circle-stroke-width': 2,
          'circle-stroke-color': '#ffffff'
        }
      });
    }

    // 3. Add Projection Lines (Drone to Target)
    const projectionLines = validationData.map(v => {
      const bestObs = v.final_target.best_observation;
      if (!bestObs) return null;
      return {
        type: 'Feature',
        geometry: {
          type: 'LineString',
          coordinates: [
            [bestObs.longitude, bestObs.latitude],
            [v.final_target.final_gps.lon, v.final_target.final_gps.lat]
          ]
        }
      };
    }).filter(f => f !== null);

    if (map.getSource('projection-lines')) {
      map.getSource('projection-lines').setData({
        type: 'FeatureCollection',
        features: projectionLines
      });
    } else {
      map.addSource('projection-lines', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: projectionLines }
      });
      map.addLayer({
        id: 'projection-lines-layer',
        type: 'line',
        source: 'projection-lines',
        paint: {
          'line-color': '#ffaa00',
          'line-width': 1,
          'line-opacity': 0.7
        }
      });
    }

    return () => {
      // Cleanup layers/sources on unmount if needed, though they can persist if map stays mounted.
    };
  }, [map, validationData]);

  return null;
};
