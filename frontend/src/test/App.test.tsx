import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import App from '../App';

describe('AERIS Command Dashboard & Navigation', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders simulated banner, KPIs, and switches modules cleanly', async () => {
    const demoDisaster = {
      id: 1,
      name: 'SIMULATED: Kaveri Delta Monsoon Flood Scenario',
      disaster_type: 'flood',
      location_name: 'Tiruchirappalli Basin',
      description: 'Simulated',
      center_lat: 10.805,
      center_lon: 78.685,
      affected_radius_km: 6.5,
      status: 'ACTIVE',
      is_demo: true,
      provenance: 'SIMULATED',
      prioritisation_weights: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    const fetchMock = vi.fn(async (url: string) => {
      const path = String(url);
      if (path.includes('/api/disasters')) {
        return new Response(JSON.stringify([demoDisaster]), { status: 200 });
      }
      if (path.includes('/api/dashboard/summary')) {
        return new Response(
          JSON.stringify({
            has_active_scenario: true,
            disaster: demoDisaster,
            is_demo: true,
            simulation_banner: 'SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS.',
            kpis: {
              total_affected_zones: 4,
              critical_high_zones: 2,
              total_detections: 9,
              detected_people: 1,
              total_damage_assessments: 3,
              road_blockages: 2,
              available_resources: 5,
              recommended_deployments: 4,
              critical_facilities: 4,
              affected_facilities: 2,
              total_files: 3,
              georeferenced_files: 2,
              avg_confidence: 0.72,
              avg_uncertainty: 0.28,
            },
            charts: {
              damage_distribution: [{ name: 'moderate', value: 2 }],
              priority_distribution: [{ name: 'HIGH', value: 2 }],
              resource_allocation: [{ name: 'Available Units', value: 5 }],
              detection_confidence: [{ band: '0.4-0.7', count: 5 }],
              detection_labels: [],
              analysis_timeline: [],
            },
            vision_runtime: {
              ultralytics_installed: false,
              yolo_loaded: false,
              device: 'cpu',
              fallback_active: true,
              fallback_reason: null,
              capability_note: 'Generic COCO detector',
            },
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    vi.stubGlobal('fetch', fetchMock);

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/SIMULATED DEMONSTRATION DATA/i)).toBeInTheDocument();
    });
    expect(screen.getByText('Priority Zones')).toBeInTheDocument();
    expect(screen.getByText('CV Detections')).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Upload & CV Analysis/i));
    expect(await screen.findByText(/Disaster Data Ingestion & CV Queue/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Human Verification & Active ID/i));
    expect(await screen.findByText(/Active Verification Priority Ranking/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Reports & Geo Exports/i));
    expect(await screen.findByText(/Assessment Reports & Geospatial Exports/i)).toBeInTheDocument();
  });
});
