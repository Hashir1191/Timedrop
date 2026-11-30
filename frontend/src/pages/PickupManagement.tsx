import { type FormEvent, useCallback, useContext, useEffect, useState } from "react";
import { CalendarClock, Check, Clock3, MapPin, Package, RefreshCw, Truck, X } from "lucide-react";
import { AuthContext } from "../auth";
import {
  assignMerchantPickup, getDeliveryPartners, getMerchantPickups, getOperationsPickups,
  getParcels, getPartnerPickups, requestMerchantPickup, respondToMerchantPickup,
  type MerchantPickup,
} from "../api";
import type { DeliveryPartner, Parcel } from "../types";

function todayLocal() {
  const now = new Date();
  return [now.getFullYear(), String(now.getMonth()+1).padStart(2,"0"), String(now.getDate()).padStart(2,"0")].join("-");
}
function messageOf(error: unknown) { return error instanceof Error ? error.message : "Something went wrong. Please try again."; }

export default function PickupManagement() {
  const auth = useContext(AuthContext);
  const token = auth?.token || "";
  const role = auth?.user?.role;
  const [items,setItems] = useState<MerchantPickup[]>([]);
  const [parcels,setParcels] = useState<Parcel[]>([]);
  const [partners,setPartners] = useState<DeliveryPartner[]>([]);
  const [parcelId,setParcelId] = useState("");
  const [pickupDate,setPickupDate] = useState(todayLocal());
  const [start,setStart] = useState("10:00");
  const [end,setEnd] = useState("13:00");
  const [assignments,setAssignments] = useState<Record<number,string>>({});
  const [loading,setLoading] = useState(true);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const [notice,setNotice] = useState("");

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true); setError("");
    try {
      if (role === "merchant") {
        const [pickupRows,parcelRows] = await Promise.all([getMerchantPickups(token),getParcels(token)]);
        setItems(pickupRows); setParcels(parcelRows.filter(p => ["registered","scheduled"].includes(p.status)));
      } else if (role === "admin") {
        const [pickupRows,partnerRows] = await Promise.all([getOperationsPickups(token),getDeliveryPartners(token)]);
        setItems(pickupRows); setPartners(partnerRows.filter(p => p.is_active && p.is_available));
      } else if (role === "delivery_partner") {
        setItems(await getPartnerPickups(token));
      }
    } catch (err) { setError(messageOf(err)); }
    finally { setLoading(false); }
  },[token,role]);

  useEffect(() => { void load(); },[load]);

  async function createRequest(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      await requestMerchantPickup(token,{parcel_id:Number(parcelId),pickup_date:pickupDate,window_start:start,window_end:end});
      setParcelId(""); setNotice("Pickup request submitted to TimeDrop operations."); await load();
    } catch(err) { setError(messageOf(err)); }
    finally { setBusy(false); }
  }

  async function assign(item: MerchantPickup) {
    const partnerId=Number(assignments[item.id]);
    if (!partnerId) { setError("Choose an available delivery partner first."); return; }
    setBusy(true); setError(""); setNotice("");
    try { await assignMerchantPickup(token,item.id,partnerId); setNotice("Pickup assigned successfully."); await load(); }
    catch(err) { setError(messageOf(err)); } finally { setBusy(false); }
  }

  async function partnerAction(item: MerchantPickup, action:"accept"|"decline"|"collected") {
    setBusy(true); setError(""); setNotice("");
    try {
      await respondToMerchantPickup(token,item.id,action);
      setNotice(action==="collected"?"Collection confirmed and custody recorded.":`Pickup ${action}ed.`);
      await load();
    } catch(err) { setError(messageOf(err)); } finally { setBusy(false); }
  }

  const title=role==="merchant"?"Schedule a pickup":role==="admin"?"Merchant pickup queue":"My pickup assignments";
  const description=role==="merchant"?"Choose a registered shipment and request a collection window from your approved business address.":role==="admin"?"Review merchant collection requests and assign available delivery partners.":"Review your assigned collections, respond to assignments and confirm physical handover.";

  return <div className="page-container" style={{maxWidth:1180,margin:"0 auto",padding:"28px 24px"}}>
    <div className="page-heading" style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:16,marginBottom:24}}>
      <div><div className="eyebrow">TIMEDROP · COLLECTION OPERATIONS</div><h1>{title}</h1><p>{description}</p></div>
      <button className="secondary-button" onClick={()=>void load()} disabled={loading||busy}><RefreshCw size={15}/> Refresh</button>
    </div>
    {error && <div className="alert-error" role="alert">{error}</div>}
    {notice && <div className="alert-success" role="status">{notice}</div>}

    {role==="merchant" && <form onSubmit={createRequest} style={{background:"var(--surface, white)",border:"1px solid var(--border, #e5eaf1)",borderRadius:16,padding:20,marginBottom:24}}>
      <h2 style={{marginTop:0}}>New pickup request</h2>
      <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(170px,1fr))",gap:14}}>
        <label>Shipment<select required value={parcelId} onChange={e=>setParcelId(e.target.value)}><option value="">Select shipment</option>{parcels.map(p=><option key={p.id} value={p.id}>{p.tracking_number} · {p.recipient_name}</option>)}</select></label>
        <label>Pickup date<input required type="date" min={todayLocal()} value={pickupDate} onChange={e=>setPickupDate(e.target.value)}/></label>
        <label>Window starts<input required type="time" value={start} onChange={e=>setStart(e.target.value)}/></label>
        <label>Window ends<input required type="time" min={start} value={end} onChange={e=>setEnd(e.target.value)}/></label>
      </div>
      <p style={{color:"var(--muted,#718096)",fontSize:13}}>Collection address will be taken from your approved merchant application.</p>
      <button className="primary-button" type="submit" disabled={busy||!parcelId||end<=start}><CalendarClock size={16}/> {busy?"Submitting…":"Request pickup"}</button>
    </form>}

    <section style={{display:"grid",gap:14}}>
      {loading ? <div className="empty-state">Loading pickup requests…</div> : items.length===0 ? <div className="empty-state"><Package size={24}/><h3>No pickup requests yet</h3><p>New merchant collection requests will appear here.</p></div> : items.map(item=><article key={item.id} style={{background:"var(--surface, white)",border:"1px solid var(--border,#e5eaf1)",borderRadius:16,padding:18,display:"grid",gap:12}}>
        <div style={{display:"flex",justifyContent:"space-between",gap:12,flexWrap:"wrap"}}>
          <div><strong>{item.tracking_number}</strong><div style={{color:"var(--muted,#718096)",fontSize:13}}>{item.recipient_name} · {role!=="merchant"?item.merchant_name:"Your shipment"}</div></div>
          <span className="status-badge">{item.status.replaceAll("_"," ")}</span>
        </div>
        <div style={{display:"flex",gap:18,flexWrap:"wrap",fontSize:13,color:"var(--muted,#718096)"}}>
          <span><CalendarClock size={14} style={{verticalAlign:"middle"}}/> {item.pickup_date}</span>
          <span><Clock3 size={14} style={{verticalAlign:"middle"}}/> {item.window_start.slice(0,5)}–{item.window_end.slice(0,5)}</span>
          <span><MapPin size={14} style={{verticalAlign:"middle"}}/> {item.pickup_address}, {item.pickup_city} {item.pickup_pincode}</span>
        </div>
        {item.partner_name && <div style={{fontSize:13}}>Assigned partner: <strong>{item.partner_name}</strong></div>}
        {role==="admin" && ["requested","declined"].includes(item.status) && <div style={{display:"flex",gap:10,flexWrap:"wrap"}}>
          <select aria-label="Available delivery partner" value={assignments[item.id]||""} onChange={e=>setAssignments(old=>({...old,[item.id]:e.target.value}))}><option value="">Select available partner</option>{partners.map(p=><option key={p.id} value={p.id}>{p.full_name} · {p.vehicle_type}</option>)}</select>
          <button className="primary-button" disabled={busy||!assignments[item.id]} onClick={()=>void assign(item)}><Truck size={15}/> Assign partner</button>
        </div>}
        {role==="delivery_partner" && item.status==="assigned" && <div style={{display:"flex",gap:8,flexWrap:"wrap"}}>
          <button className="primary-button" disabled={busy} onClick={()=>void partnerAction(item,"accept")}><Check size={15}/> Accept</button>
          <button className="secondary-button" disabled={busy} onClick={()=>void partnerAction(item,"decline")}><X size={15}/> Decline</button>
        </div>}
        {role==="delivery_partner" && item.status==="accepted" && <button className="primary-button" style={{justifySelf:"start"}} disabled={busy} onClick={()=>void partnerAction(item,"collected")}><Check size={15}/> Confirm collection</button>}
        {item.partner_note && <p style={{margin:0,fontSize:13,color:"var(--muted,#718096)"}}>Partner note: {item.partner_note}</p>}
      </article>)}
    </section>
  </div>;
}
