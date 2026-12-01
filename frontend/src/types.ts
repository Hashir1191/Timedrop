export type User = {
  id: number; email: string; full_name: string;
  role: "admin" | "customer" | "delivery_partner" | "merchant"; is_active: boolean; created_at: string;
};
export type Parcel = {
  id: number; tracking_number: string; recipient_name: string; phone: string;
  address_line: string; city: string; state: string; pincode: string;
  delivery_instructions: string | null; preferred_delivery_date: string | null;
  status: string; created_at: string; warehouse_location?: string | null;
};
export type WarehouseParcel = Parcel & { can_update_location: boolean; custody_event_type: string | null };
export type DeliverySlot = { id:number; delivery_date:string; start_time:string; end_time:string; capacity:number; booked_count:number; remaining_capacity:number; is_active:boolean };
export type Booking = { id:number; parcel_id:number; slot_id:number; delivery_date:string; start_time:string; end_time:string; status:string; booked_at:string; updated_at:string };
export type AdminBooking = { id:number; parcel_id:number; slot_id:number; status:"booked"|"cancelled"; booked_at:string; updated_at:string; parcel:Parcel; slot:{id:number;delivery_date:string;start_time:string;end_time:string;capacity:number;booked_count:number;is_active:boolean} };
export type ParcelCreate = { tracking_number:string; recipient_name:string; phone:string; address_line:string; city:string; state:string; pincode:string; delivery_instructions?:string; preferred_delivery_date?:string };
export type DeliveryPartner = { id:number; user_id:number; full_name:string; email:string; phone:string; vehicle_type:string; is_available:boolean; is_active:boolean; active_assignments:number; max_active_assignments:number; availability_enabled?:boolean };
export type DeliveryRouteStop = { parcel_id:number; tracking_number:string; recipient_name:string; city:string; state:string; pincode:string; delivery_date:string; slot_start:string; slot_end:string; suggested_partner_id:number|null; suggested_partner_name:string|null; route_sequence:number|null; partner_active_jobs:number; zone_key:string; recommendation:string; latitude:number|null; longitude:number|null; leg_distance_m:number|null; leg_duration_seconds:number|null; map_url:string|null; route_geometry:[number,number][]|null };
export type DeliveryRoutePlan = { delivery_date:string; generated_at:string; total_unassigned:number; recommended:number; unassigned_without_partner:number; mapping_enabled:boolean; routing_provider:string; stops:DeliveryRouteStop[] };
export type DeliveryAssignment = { id:number; parcel_id:number; partner_id:number; status:string; assigned_at:string; updated_at:string; tracking_number:string; recipient_name:string; phone:string; address_line:string; city:string; state:string; pincode:string; delivery_date:string; start_time:string; end_time:string; partner_name:string; estimated_delivery_start:string|null; estimated_delivery_end:string|null; handover_signature_required?:boolean; handover_signed_at?:string|null };

export type DeliveryLiveLocation = {
  parcel_id:number; assignment_id:number; location_status:"live"|"stale"|"awaiting_location";
  latitude:number|null; longitude:number|null; accuracy_meters:number|null;
  recorded_at:string|null; is_live:boolean;
  estimated_delivery_start:string|null; estimated_delivery_end:string|null;
};

export type SupportCaseMessage = {id:number;author_id:number;author_name:string;body:string;is_internal:boolean;created_at:string};
export type SupportCaseAttachment = {id:number;filename:string;content_type:string;file_size:number;sha256:string;uploader_id:number;is_internal:boolean;created_at:string};
export type SupportCase = {
  id:number;case_number:string;customer_id:number;customer_name:string;parcel_id:number|null;tracking_number:string|null;
  category:string;subject:string;description:string;status:string;priority:string;assigned_to_id:number|null;
  assigned_to_name:string|null;created_at:string;updated_at:string;resolved_at:string|null;messages:SupportCaseMessage[];attachments:SupportCaseAttachment[];
};

export type DeliveryEvent = {
  id:number; assignment_id:number; parcel_id:number; actor_id:number; actor_name:string;
  event_type:string; from_status:string|null; to_status:string; note:string|null; created_at:string;
};

export type NotificationItem = {
  id:number; user_id:number; parcel_id:number|null; event_type:string;
  title:string; message:string; action_url?:string|null; created_at:string; read_at:string|null;
};

export type ParcelIntake = {
  id:number; tracking_number:string; recipient_name:string; city:string; state:string;
  pincode:string; status:string; received_from:string; package_condition:string;
  received_at:string; customer_email:string|null;
};
export type CustodyEvent = {
  id:number; parcel_id:number; actor_id:number; event_type:string;
  package_condition:string|null; received_from:string|null; handed_to:string|null;
  note:string|null; created_at:string;
};

export type ParcelTimelineEvent = {
  id: string; event_type: string; title: string; description: string;
  status: string; created_at: string;
};

export type PartnerPerformance = {
 partner_id:number; partner_name:string; total_assignments:number; delivered:number;
 failed:number; active:number; success_rate:number; average_delivery_hours:number|null;
};
export type DailyDeliveryMetric = { day:string; assigned:number; delivered:number; failed:number };
export type OperationsAnalytics = {
 start_date:string; end_date:string; parcels_created:number; assignments_created:number;
 delivered:number; failed:number; active:number; success_rate:number;
 average_delivery_hours:number|null; partner_count:number;
 partners:PartnerPerformance[]; daily:DailyDeliveryMetric[];
};


export type ServiceArea = {
  id:number;
  pincode:string;
  city:string;
  state:string;
  is_active:boolean;
  created_at:string;
  updated_at:string;
};
export type ServiceabilityCheck = {
  pincode:string;
  serviceable:boolean;
  city:string|null;
  state:string|null;
  message:string;
};


export type DeliveryBlackoutDate = {
  id:number;
  delivery_date:string;
  reason:string;
  is_active:boolean;
  created_by_id:number;
  created_at:string;
  updated_at:string;
};


export type DeliveryBlackoutStatus = {
  delivery_date:string;
  is_blackout:boolean;
  reason:string|null;
};


export type OperationsAuditEvent = {
  id:number;
  actor_id:number;
  actor_name:string;
  action:string;
  entity_type:string;
  entity_id:number;
  summary:string;
  changed_fields:string[];
  created_at:string;
};

export type MerchantPickup = {
 id:number; parcel_id:number; tracking_number:string; recipient_name:string;
 merchant_id:number; merchant_name:string; partner_id:number|null; partner_name:string|null;
 pickup_date:string; window_start:string; window_end:string;
 pickup_address:string; pickup_city:string; pickup_state:string; pickup_pincode:string;
 status:"requested"|"assigned"|"accepted"|"declined"|"collected"|"cancelled";
 merchant_note:string|null; partner_note:string|null; requested_at:string;
 assigned_at:string|null; collected_at:string|null;
};

export type OperationsLiveDelivery = {
  assignment_id:number; parcel_id:number; tracking_number:string; recipient_name:string;
  destination:string; partner_name:string;
  location_status:"live"|"stale"|"awaiting_location";
  latitude:number|null; longitude:number|null; accuracy_meters:number|null;
  recorded_at:string|null; estimated_delivery_start:string|null; estimated_delivery_end:string|null;
};
