import { useCallback, useEffect, useState } from "react";
import { Clock3, MapPin, RefreshCw, Signal, SignalLow, Truck } from "lucide-react";
import { getOperationsLiveTracking } from "../api";
import { useAuth } from "../auth";
import type { OperationsLiveDelivery } from "../types";

function timeLabel(value:string|null){
  if(!value)return "No GPS update received";
  const date=new Date(value);
  return Number.isNaN(date.getTime())?"Unknown update time":date.toLocaleString("en-IN",{dateStyle:"medium",timeStyle:"short"});
}
function mapUrl(latitude:number,longitude:number){
  const delta=0.012;
  const bounds=[longitude-delta,latitude-delta,longitude+delta,latitude+delta].map(value=>value.toFixed(6)).join(",");
  return "https://www.openstreetmap.org/export/embed.html?bbox="+bounds+"&layer=mapnik&marker="+latitude.toFixed(6)+","+longitude.toFixed(6);
}

export default function LiveTracking(){
  const {token}=useAuth();
  const [items,setItems]=useState<OperationsLiveDelivery[]>([]);
  const [loading,setLoading]=useState(true);
  const [refreshing,setRefreshing]=useState(false);
  const [error,setError]=useState("");

  const load=useCallback(async()=>{
    if(!token)return;
    setRefreshing(true);
    setError("");
    try{setItems(await getOperationsLiveTracking(token));}
    catch(err){setError(err instanceof Error?err.message:"Unable to load active delivery locations.");}
    finally{setLoading(false);setRefreshing(false);}
  },[token]);

  useEffect(()=>{
    let interval:number|undefined;
    const sync=()=>{
      if(interval!==undefined)window.clearInterval(interval);
      if(document.visibilityState!=="visible")return;
      void load();
      interval=window.setInterval(()=>void load(),20000);
    };
    sync();
    document.addEventListener("visibilitychange",sync);
    return()=>{if(interval!==undefined)window.clearInterval(interval);document.removeEventListener("visibilitychange",sync);};
  },[load]);

  const live=items.filter(item=>item.location_status==="live").length;
  const stale=items.filter(item=>item.location_status==="stale").length;
  const awaiting=items.filter(item=>item.location_status==="awaiting_location").length;

  return <div className="page-content live-ops-page">
    <div className="page-heading"><div><div className="eyebrow">OPERATIONS CONTROL</div><h1>Live delivery tracking</h1><p>Monitor active deliveries using the latest GPS positions shared by delivery partners.</p></div><button className="secondary-button" onClick={()=>void load()} disabled={refreshing}><RefreshCw size={14}/>{refreshing?"Refreshing…":"Refresh"}</button></div>
    {error&&<div className="alert-error" role="alert">{error}</div>}
    <div className="live-ops-metrics">
      <div><span className="live-ops-dot live"/><span>Live positions</span><strong>{live}</strong></div>
      <div><span className="live-ops-dot stale"/><span>Stale positions</span><strong>{stale}</strong></div>
      <div><span className="live-ops-dot waiting"/><span>Awaiting GPS</span><strong>{awaiting}</strong></div>
      <div><span className="live-ops-dot total"/><span>Active deliveries</span><strong>{items.length}</strong></div>
    </div>
    {loading?<div className="live-ops-empty">Loading active delivery positions…</div>:items.length===0?<div className="panel live-ops-empty"><Truck size={24}/><strong>No active deliveries</strong><span>Deliveries appear here after a partner starts the delivery.</span></div>:
      <div className="live-ops-grid">{items.map(item=>{
        const hasPoint=item.latitude!==null&&item.longitude!==null;
        return <article className="panel live-ops-card" key={item.assignment_id}>
          <div className="live-ops-card-head"><div><span className="live-ops-tracking">{item.tracking_number}</span><h2>{item.recipient_name}</h2></div><span className={"live-ops-status "+item.location_status}>{item.location_status==="live"?<Signal size={13}/>:item.location_status==="stale"?<SignalLow size={13}/>:<Clock3 size={13}/>} {item.location_status.replace("_"," ")}</span></div>
          {hasPoint?<iframe className="live-ops-map" title={"Latest position for "+item.tracking_number} src={mapUrl(item.latitude!,item.longitude!)} loading="lazy" referrerPolicy="strict-origin-when-cross-origin"/>:<div className="live-ops-no-map"><MapPin size={20}/><strong>{item.location_status==="awaiting_location"?"Waiting for partner GPS":"No recent coordinates"}</strong><span>The map will appear when a valid position is received.</span></div>}
          <div className="live-ops-details"><div><span>DELIVERY PARTNER</span><strong>{item.partner_name}</strong></div><div><span>DESTINATION</span><strong>{item.destination}</strong></div><div><span>LAST GPS UPDATE</span><strong>{timeLabel(item.recorded_at)}</strong></div>{item.accuracy_meters!==null&&<div><span>GPS ACCURACY</span><strong>±{Math.round(item.accuracy_meters)} m</strong></div>}</div>
          {item.estimated_delivery_start&&item.estimated_delivery_end&&<div className="live-ops-eta"><Clock3 size={14}/> ETA {new Date(item.estimated_delivery_start).toLocaleTimeString("en-IN",{hour:"2-digit",minute:"2-digit"})} – {new Date(item.estimated_delivery_end).toLocaleTimeString("en-IN",{hour:"2-digit",minute:"2-digit"})}</div>}
        </article>;
      })}</div>}
    <p className="page-footnote">Positions refresh every 20 seconds while this page is visible. A position is considered live for up to 2 minutes after its last update. GPS access is limited to operations staff.</p>
  </div>;
}
