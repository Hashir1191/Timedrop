import { useEffect, useState } from "react";
import { CheckCircle2, Clock3, MapPin, RefreshCw, Truck } from "lucide-react";
import { confirmPartnerPickupCollection, decidePartnerPickup, getPartnerPickups } from "../api";
import { useAuth } from "../auth";
import type { MerchantPickup } from "../types";
const label=(s:string)=>s.replace(/_/g," ").replace(/\b\w/g,(c:string)=>c.toUpperCase());
export default function PartnerPickups(){
 const {token}=useAuth();const [items,setItems]=useState<MerchantPickup[]>([]);const [loading,setLoading]=useState(true);const [busy,setBusy]=useState<number|null>(null);const [error,setError]=useState("");const [notice,setNotice]=useState("");
 async function refresh(){if(!token)return;setLoading(true);setError("");try{setItems(await getPartnerPickups(token));}catch(e){setError(e instanceof Error?e.message:"Unable to load assigned pickups.");}finally{setLoading(false);}}
 useEffect(()=>{void refresh();},[token]);
 async function act(item:MerchantPickup,action:"accept"|"decline"|"collect"){if(!token)return;setBusy(item.id);setError("");setNotice("");try{if(action==="collect")await confirmPartnerPickupCollection(token,item.id);else await decidePartnerPickup(token,item.id,action);setNotice(action==="collect"?"Collection confirmed. Custody history has been updated.":action==="accept"?"Pickup accepted.":"Pickup declined.");await refresh();}catch(e){setError(e instanceof Error?e.message:"Unable to update pickup.");}finally{setBusy(null);}}
 return <div className="pickup-page"><div className="page-heading"><div><div className="eyebrow">DELIVERY PARTNER</div><h1>Merchant pickups</h1><p>Accept assigned collections and confirm physical handover.</p></div><button className="secondary-button" onClick={()=>void refresh()} disabled={loading}><RefreshCw size={14}/> Refresh</button></div>
  {error&&<div className="alert-error" role="alert">{error}</div>}{notice&&<div className="merchant-review-notice" role="status">{notice}</div>}
  {loading?<div className="panel pickup-empty"><span className="pickup-skeleton"/></div>:!items.length?<div className="panel pickup-empty"><Truck size={26}/><strong>No pickup assignments yet</strong><span>New assignments from operations will appear here.</span></div>:
   <div className="pickup-partner-grid">{items.map((item,index)=><article className="panel pickup-partner-card motion-enter" style={{animationDelay:`${Math.min(index,6)*60}ms`}} key={item.id}>
    <div className="pickup-request-top"><div><strong>{item.tracking_number}</strong><span>{item.recipient_name} · {item.merchant_name}</span></div><span className={`pickup-status pickup-status-${item.status}`}>{label(item.status)}</span></div>
    <div className="pickup-partner-address"><MapPin size={16}/><div>{item.pickup_address}<small>{item.pickup_city}, {item.pickup_state} {item.pickup_pincode}</small></div></div>
    <div className="pickup-request-meta"><span><Clock3 size={14}/>{new Date(item.pickup_date+"T00:00:00").toLocaleDateString("en-IN",{day:"2-digit",month:"short"})}</span><span>{item.window_start.slice(0,5)}–{item.window_end.slice(0,5)}</span></div>
    {item.merchant_note&&<p className="pickup-merchant-note">Merchant note: {item.merchant_note}</p>}
    <div className="pickup-partner-actions">{item.status==="assigned"? <><button className="secondary-button" disabled={busy===item.id} onClick={()=>void act(item,"decline")}>Decline</button><button className="primary-button" disabled={busy===item.id} onClick={()=>void act(item,"accept")}>{busy===item.id?"Saving…":"Accept pickup"}</button></>:item.status==="accepted"?<button className="primary-button" disabled={busy===item.id} onClick={()=>void act(item,"collect")}><CheckCircle2 size={15}/>{busy===item.id?"Confirming…":"Confirm collection"}</button>:item.status==="collected"?<span className="pickup-collected"><CheckCircle2 size={14}/> Collection confirmed</span>:<span className="pickup-partner-name">{item.partner_note||"No further action required"}</span>}</div>
   </article>)}</div>}
 </div>;
}
