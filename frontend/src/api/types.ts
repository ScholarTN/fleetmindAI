export type Role = "admin" | "dispatcher" | "driver_manager" | "fleet_manager" | "safety_manager";

export interface User {
  id: string; email: string; full_name: string; role: Role; is_active: boolean; created_at: string; last_login?: string | null;
}
export interface Page<T> { items: T[]; total: number; limit: number; offset: number }

export interface Driver {
  id: string; first_name: string; last_name: string; full_name: string; email: string; phone: string;
  cdl_number: string; cdl_expiry: string; date_of_hire: string; home_base: string; current_location: string | null;
  current_lat: number | null; current_lon: number | null;
  status: string; availability: "available" | "limited" | "unavailable" | "home_time";
  hos_drive_remaining: number; hos_duty_remaining: number; hos_cycle_remaining: number; hos_violations: number;
  on_time_delivery_rate: number; total_miles_ytd: number; safety_score: number; detention_hours_mtd: number;
  loads_completed: number; assigned_truck_id: string | null; assigned_trailer_id: string | null;
  current_load_id: string | null; notes: string | null; is_active: boolean; created_at: string;
}

export interface Truck {
  id: string; truck_number: string; vin: string; license_plate: string; make: string; model: string; year: number;
  fuel_type: string; status: "available" | "assigned" | "in_transit" | "maintenance" | "out_of_service";
  mileage: number; fuel_level: number; tank_capacity_gal: number; current_location: string | null;
  current_lat: number | null; current_lon: number | null; last_service_date: string | null;
  last_service_mileage: number; service_interval_miles: number; miles_since_service: number;
  next_service_date: string | null; assigned_driver_id: string | null; assigned_trailer_id: string | null;
  current_load_id: string | null; notes: string | null;
}

export interface Trailer {
  id: string; trailer_number: string; trailer_type: string; length_ft: number; capacity_lbs: number;
  status: string; assigned_truck_id: string | null; current_location: string | null;
  last_inspection_date: string | null; next_inspection_due: string | null; notes: string | null;
}

export type LoadStatus = "pending" | "assigned" | "at_pickup" | "loaded" | "in_transit" | "at_delivery" | "delivered" | "cancelled";
export interface Load {
  id: string; load_number: string; origin_city: string; origin_state: string; dest_city: string; dest_state: string;
  origin_address: string | null; dest_address: string | null; estimated_miles: number;
  pickup_appointment: string; delivery_appointment: string; pickup_actual: string | null; delivery_actual: string | null;
  commodity: string; weight_lbs: number; trailer_type_required: string; status: LoadStatus;
  priority: "low" | "normal" | "high" | "critical"; assigned_driver_id: string | null; assigned_truck_id: string | null;
  assigned_trailer_id: string | null; customer_name: string; customer_reference: string | null; rate_usd: number;
  rate_per_mile: number; progress_pct: number; predicted_eta: string | null; notes: string | null;
}

export interface Incident {
  id: string; incident_number: string; incident_type: string; severity: "low" | "medium" | "high" | "critical";
  title: string; description: string; location: string | null; driver_id: string | null; load_id: string | null;
  truck_id: string | null; ai_recommended_action: string | null; is_resolved: boolean; resolved_at: string | null;
  resolution_notes: string | null; occurred_at: string;
}

export interface MaintenanceRecord {
  id: string; truck_id: string; maintenance_type: string; status: "scheduled" | "in_progress" | "completed" | "cancelled";
  description: string; scheduled_date: string; completed_date: string | null; odometer: number | null;
  cost_usd: number; vendor: string | null; notes: string | null;
}

export interface FuelLog {
  id: string; truck_id: string; driver_id: string | null; gallons: number; price_per_gallon: number;
  total_cost: number; odometer: number; location: string | null; fueled_at: string;
}

export interface Alert { level: "critical" | "warning" | "info"; category: string; title: string; detail: string; entity_id: string }

export interface Dashboard {
  kpis: {
    active_loads: number; in_transit: number; pending_loads: number; delivered_30d: number; revenue_30d: number;
    rate_per_mile_30d: number; on_time_rate_30d: number | null; fleet_utilization: number; available_drivers: number;
    available_trucks: number; open_incidents: number; critical_incidents: number; fuel_cost_30d: number;
    maintenance_cost_30d: number; operating_ratio_30d: number | null;
  };
  drivers: { total: number; by_availability: Record<string, number>; avg_safety_score: number; low_hos: number };
  trucks: { total: number; by_status: Record<string, number>; service_due_14d: number; utilization_rate: number };
  loads: { by_status: Record<string, number> };
  incidents: { open: number; open_by_severity: Record<string, number>; by_type: Record<string, number> };
  trend: { date: string; revenue: number; loads: number; miles: number }[];
  top_customers: { customer: string; revenue: number }[];
  top_lanes: { lane: string; loads: number; revenue: number; miles: number }[];
  alerts: Alert[];
  cached: boolean;
}

export interface LivePosition {
  truck_id: string; truck_number: string; status: string; lat: number; lon: number; location: string | null;
  fuel_level: number; driver_name: string | null; load_number: string | null; load_id: string | null;
  origin: string | null; destination: string | null; progress_pct: number | null;
}

export interface Recommendation {
  driver_id: string; driver_name: string; location: string | null; score: number;
  score_breakdown: Record<string, number>; deadhead_miles: number; hos_drive_remaining: number;
  safety_score: number; on_time_rate: number; suggested_truck_id: string | null; suggested_truck_number: string | null;
  suggested_trailer_id: string | null; suggested_trailer_number: string | null; reasons: string[]; warnings: string[];
}
export interface RecommendationResult {
  load_id: string; load_number: string; lane: string; miles: number;
  trip_plan: { drive_hours: number; elapsed_hours: number; rest_periods: number; breaks: number };
  recommendations: Recommendation[]; candidates_evaluated: number;
}

export interface EtaResult {
  load_id: string; load_number: string; status: string; eta: string | null; delivery_appointment?: string;
  slack_hours?: number; on_time_probability: number; risk?: "low" | "medium" | "high";
  remaining_miles?: number; total_hours?: number; factors: string[];
}

export interface MaintenanceRisk {
  truck_id: string; truck_number: string; make: string; model: string; status: string; risk_score: number;
  risk_level: "low" | "medium" | "high" | "critical"; failure_probability_30d: number; days_to_service: number;
  miles_since_service: number; components: Record<string, number>; factors: string[]; recommended_action: string;
}

export interface DriverInsight {
  driver_id: string; driver_name: string; score: number; tier: string; components: Record<string, number>;
  strengths: string[]; improvements: string[]; safety_score: number; on_time_rate: number; miles_ytd: number;
  hos_violations: number;
}

export interface RouteResult {
  start: string; optimized_stops: string[]; legs: { from: string; to: string; miles: number; drive_hours: number }[];
  total_miles: number; original_miles: number; miles_saved: number; savings_pct: number; drive_hours: number;
  elapsed_hours: number; rest_periods: number; breaks: number; fuel_gallons: number; fuel_cost: number; co2_kg: number;
  path: { name: string; lat: number; lon: number }[]; algorithm: string;
}

export interface FuelAnalytics {
  period_days: number; total_gallons: number; total_cost: number; avg_price_per_gallon: number;
  fleet_avg_mpg: number | null; co2_tonnes: number;
  per_truck: { truck_id: string; truck_number: string; fills: number; total_cost: number; miles: number;
    mpg: number | null; cost_per_mile: number | null; vs_fleet_pct: number | null }[];
  weekly: { week: string; gallons: number; cost: number }[]; insights: string[];
}

export interface ChatMessage {
  role: "user" | "assistant"; content: string; provider?: string; model?: string | null;
  tools_used?: string[]; sources?: { title: string; source: string }[]; pending?: boolean;
}
