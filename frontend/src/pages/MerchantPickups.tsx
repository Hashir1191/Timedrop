import { useEffect, useMemo, useState } from "react";
import { CalendarClock, CheckCircle2, Clock3, Package, Plus, RefreshCw, Truck } from "lucide-react";
import { cancelMerchantPickup, getMerchantPickups, getParcels, requestMerchantPickup } from "../api";
import { useAuth } from "../auth";
import type { MerchantPickup, Parcel } from "../types";

function localDate(days=0) {
 const value=new Date();value.setDate(value.getDate()+days);
 return [value.getFullYear(),String(value.getMonth()+1).padStart(2,"0"),String(value.getDate()).padStart(2,"0")].join("-");
}
const statusLabel=(status:string)=>status.replace(/_/g," ").replace(/\b\w/g,(c:string)=>c.toUpperCase());

export default function MerchantPickups(){
 const {token}=useAuth();
 const [parcels,setParcels]=useState<Parcel[]>([]);
 const [items,setItems]=useState<MerchantPickup[]>([]);
 const [parcelId,setParcelId]=useState("");
 const [pickupDate,setPickupDate]=useState(localDate(1));
 const [start,setStart]=useState("10:00");
 const [end,setEnd]=useState("13:00");
 const [note,setNote]=useState("");
 const [loading,setLoading]=useState(true);
 const [saving,setSaving]=useState(false);
 const [error,setError]=useState("");
 const [notice,setNotice]=useState("");
 async function refresh(){
  if(!token)return;setLoading(true);setError("");
  try{const [p,r]=await Promise.all([getParcels(token),getMerchantPickups(token)]);setParcels(p);setItems(r);}
  catch(e){setError(e instanceof Error?e.message:"Unable to load pickup requests.");}
  finally{setLoading(false);}
 }
 useEffect(()=>{void refresh();},[token]);
 const activeParcelIds=useMemo(()=>new Set(items.filter(x=>["requested","assigned","accepted"].includes(x.status)).map(x=>x.parcel_id)),[items]);
 const eligible=parcels.filter(p=>!activeParcelIds.has(p.id)&&!["delivered","cancelled"].includes(p.status));
 async function submit(e:React.FormEvent){
  e.preventDefault();if(!token||!parcelId)return;setSaving(true);setError("");setNotice("");
  try{
   await requestMerchantPickup(token,{parcel_id:Number(parcelId),pickup_date:pickupDate,window_start:start,window_end:end,merchant_note:note.trim()||undefined});
   setNotice("Pickup request submitted. Operations will assign a delivery partner.");setParcelId("");setNote("");await refresh();
  }catch(err){setError(err instanceof Error?err.message:"Unable to submit pickup request.");}
  finally{setSaving(false);}
 }
 async function cancel(id:number){
  if(!token)return;setError("");setNotice("");
  try{await cancelMerchantPickup(token,id);setNotice("Pickup request cancelled.");await refresh();}
  catch(err){setError(err instanceof Error?err.message:"Unable to cancel pickup.");}
 }
 return <div className="pickup-page">
  <div className="page-heading"><div><div className="eyebrow">MERCHANT WORKSPACE</div><h1>Pickup scheduling</h1><p>Arrange a collection from your registered business address.</p></div><button className="secondary-button" onClick={()=>void refresh()} disabled={loading}><RefreshCw size={14}/> Refresh</button></div>
  <div className="pickup-intro motion-enter"><div className="pickup-intro-icon"><Truck size={22}/></div><div><strong>From shipment registration to physical collection</strong><p>Choose a shipment and a preferred collection window. TimeDrop operations will confirm the partner assignment.</p></div><span className="pickup-intro-step">01 <i/> 02 <i/> 03</span></div>
  {error&&<div className="alert-error" role="alert">{error}</div>}{notice&&<div className="merchant-review-notice" role="status">{notice}</div>}
  <div className="pickup-layout">
   <section className="panel pickup-form-card motion-enter"><div className="pickup-section-heading"><span className="pickup-step-number">01</span><div><h2>Request a pickup</h2><p>Choose a shipment and collection window.</p></div></div>
    <form onSubmit={submit} className="pickup-form">
     <label>Shipment<select required value={parcelId} onChange={e=>setParcelId(e.target.value)}><option value="">Select a shipment</option>{eligible.map(p=><option key={p.id} value={p.id}>{p.tracking_number} · {p.recipient_name} · {p.city}</option>)}</select></label>
     <div className="pickup-form-row"><label>Preferred date<input required type="date" min={localDate()} value={pickupDate} onChange={e=>setPickupDate(e.target.value)}/></label><label>From<input required type="time" value={start} onChange={e=>setStart(e.target.value)}/></label><label>Until<input required type="time" value={end} onChange={e=>setEnd(e.target.value)}/></label></div>
     <label>Collection note <span className="pickup-optional">Optional</span><textarea rows={3} maxLength={500} value={note} onChange={e=>setNote(e.target.value)} placeholder="Gate instructions, contact availability or package details"/></label>
     <div className="pickup-address-note"><CalendarClock size={16}/><span>Pickup address will use the verified address on your merchant application.</span></div>
     <button className="primary-button" type="submit" disabled={saving||!parcelId}><Plus size={15}/>{saving?"Submitting…":"Request pickup"}</button>
     {!eligible.length&&<p className="pickup-empty-hint">No eligible shipments are available. Register a shipment first or check your existing pickup requests.</p>}
    </form>
   </section>
   <section className="panel pickup-list-card motion-enter"><div className="pickup-section-heading"><span className="pickup-step-number">02</span><div><h2>Pickup history</h2><p>Track assignments and collection confirmation.</p></div><span className="pickup-count">{items.length}</span></div>
    {loading?<div className="pickup-empty"><span className="pickup-skeleton"/></div>:items.length===0?<div className="pickup-empty"><Package size={25}/><strong>No pickup requests yet</strong><span>Your requests will appear here.</span></div>:
     <div className="pickup-request-list">{items.map((item,index)=><article className="pickup-request motion-enter" style={{animationDelay:`${Math.min(index,6)*55}ms`}} key={item.id}>
      <div className="pickup-request-top"><div><strong>{item.tracking_number}</strong><span>{item.recipient_name}</span></div><span className={`pickup-status pickup-status-${item.status}`}>{statusLabel(item.status)}</span></div>
      <div className="pickup-request-meta"><span><CalendarClock size={14}/>{new Date(item.pickup_date+"T00:00:00").toLocaleDateString("en-IN",{day:"2-digit",month:"short",year:"numeric"})}</span><span><Clock3 size={14}/>{item.window_start.slice(0,5)}–{item.window_end.slice(0,5)}</span></div>
      <div className="pickup-progress"><i className={["requested","assigned","accepted","collected"].includes(item.status)?"is-done":""}/><i className={["assigned","accepted","collected"].includes(item.status)?"is-done":""}/><i className={["accepted","collected"].includes(item.status)?"is-done":""}/><i className={item.status==="collected"?"is-done":""}/></div>
      <div className="pickup-request-foot"><span>{item.partner_name? "Partner: "+item.partner_name : item.status==="requested"?"Awaiting operations assignment":item.status==="collected"?"Collection confirmed":"No partner assigned"}</span>{["requested","assigned"].includes(item.status)&&<button className="pickup-text-button" onClick={()=>void cancel(item.id)}>Cancel request</button>}</div>
      {item.status==="collected"&&item.collected_at&&<div className="pickup-collected"><CheckCircle2 size={14}/> Collected on {new Date(item.collected_at).toLocaleString("en-IN")}</div>}
     </article>)}</div>}
   </section>
  </div>
 </div>;
}
