import { useEffect, useState } from "react";
import { Check, ChevronDown, CirclePlus, LoaderCircle, MapPin, Package, Plus, Save, Settings2, SlidersHorizontal, Trash2 } from "lucide-react";
import { getMerchantWorkspaceConfig, saveMerchantWorkspaceConfig, type MerchantWorkspaceConfig, type MerchantWorkspaceCustomField, type MerchantWorkspaceLocation } from "../api";
import { useAuth } from "../auth";
import "./merchant-workspace-settings.css";

const EMPTY: MerchantWorkspaceConfig = {
  custom_fields: [], product_categories: [], locations: [],
  enabled_services: ["standard_delivery"],
  preferences: { email_updates: true, sms_updates: false, default_package_type: "parcel" },
};
const SERVICES = [
  ["standard_delivery", "Standard delivery", "Everyday parcel delivery"],
  ["express_delivery", "Express delivery", "Faster delivery preference"],
  ["same_day_delivery", "Same-day delivery", "For eligible service areas"],
  ["cash_on_delivery", "Cash on delivery", "Collect payment at destination"],
  ["prepaid", "Prepaid shipments", "Shipments paid before dispatch"],
  ["fragile_handling", "Fragile handling", "Flag delicate shipments"],
  ["insurance", "Shipment insurance", "Request cover where available"],
  ["packaging", "Packaging service", "Request packaging assistance"],
] as const;

function slug(value: string) {
  return value.toLowerCase().trim().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40);
}

export default function MerchantWorkspaceSettings() {
  const { token } = useAuth();
  const [config, setConfig] = useState<MerchantWorkspaceConfig>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [fieldLabel, setFieldLabel] = useState("");
  const [fieldType, setFieldType] = useState<MerchantWorkspaceCustomField["field_type"]>("text");
  const [fieldOptions, setFieldOptions] = useState("");
  const [category, setCategory] = useState("");
  const [location, setLocation] = useState({ name: "", address: "", city: "", state: "", pincode: "" });

  useEffect(() => {
    if (!token) return;
    getMerchantWorkspaceConfig(token).then(value => setConfig(value)).catch(err => setError(err instanceof Error ? err.message : "Unable to load workspace settings.")).finally(() => setLoading(false));
  }, [token]);

  function update(patch: Partial<MerchantWorkspaceConfig>) {
    setConfig(current => ({ ...current, ...patch }));
    setNotice("");
  }
  function addField() {
    const label = fieldLabel.trim();
    const key = slug(label);
    if (label.length < 2 || !key) { setError("Enter a valid custom field name."); return; }
    if (config.custom_fields.some(field => field.key === key)) { setError("A field with this name already exists."); return; }
    const options = fieldType === "select" ? fieldOptions.split(",").map(value => value.trim()).filter(Boolean) : [];
    if (fieldType === "select" && !options.length) { setError("Add at least one option for a dropdown field."); return; }
    update({ custom_fields: [...config.custom_fields, { key, label, field_type: fieldType, required: false, options }] });
    setFieldLabel(""); setFieldOptions(""); setFieldType("text"); setError("");
  }
  function addCategory() {
    const value = category.trim();
    if (!value) return;
    if (config.product_categories.some(item => item.toLowerCase() === value.toLowerCase())) { setError("That category already exists."); return; }
    update({ product_categories: [...config.product_categories, value] }); setCategory(""); setError("");
  }
  function addLocation() {
    if (!location.name.trim() || !location.address.trim() || !location.city.trim() || !location.state.trim() || !/^[1-9][0-9]{5}$/.test(location.pincode)) { setError("Complete all location fields and enter a valid six-digit PIN code."); return; }
    const item: MerchantWorkspaceLocation = { ...location, is_default: config.locations.length === 0 };
    update({ locations: [...config.locations, item] }); setLocation({ name: "", address: "", city: "", state: "", pincode: "" }); setError("");
  }
  function setDefaultLocation(index: number) {
    update({ locations: config.locations.map((item, i) => ({ ...item, is_default: i === index })) });
  }
  async function save() {
    if (!token) return;
    setSaving(true); setError(""); setNotice("");
    try { setConfig(await saveMerchantWorkspaceConfig(token, config)); setNotice("Your workspace configuration has been saved."); }
    catch (err) { setError(err instanceof Error ? err.message : "Unable to save workspace settings."); }
    finally { setSaving(false); }
  }

  if (loading) return <div className="merchant-config-loading"><LoaderCircle className="spin" size={22}/> Loading your workspace configuration…</div>;

  return <div className="merchant-config-page">
    <header className="merchant-config-hero">
      <div className="merchant-config-hero-icon"><SlidersHorizontal size={24}/></div>
      <div><span className="merchant-config-eyebrow">YOUR BUSINESS · YOUR WORKSPACE</span><h1>Workspace setup</h1><p>Shape your TimeDrop workspace around the way your business operates. Your configuration is private to your merchant account.</p></div>
      <button className="merchant-config-save" onClick={() => void save()} disabled={saving}><Save size={16}/>{saving ? "Saving…" : "Save changes"}</button>
    </header>

    {error && <div className="merchant-config-alert error" role="alert">{error}</div>}
    {notice && <div className="merchant-config-alert success"><Check size={16}/>{notice}</div>}

    <section className="merchant-config-section">
      <div className="merchant-config-section-heading"><div className="merchant-config-section-icon"><Settings2 size={19}/></div><div><h2>Custom shipment fields</h2><p>Add the information your team needs to capture for each shipment. You can make fields required or optional.</p></div><span className="merchant-config-count">{config.custom_fields.length}/30</span></div>
      <div className="merchant-config-inline-form">
        <label>Field name<input value={fieldLabel} onChange={e => setFieldLabel(e.target.value)} placeholder="e.g. Order reference"/></label>
        <label>Field type<select value={fieldType} onChange={e => setFieldType(e.target.value as typeof fieldType)}><option value="text">Short text</option><option value="number">Number</option><option value="date">Date</option><option value="select">Dropdown</option><option value="checkbox">Yes / No</option></select></label>
        {fieldType === "select" && <label className="wide">Dropdown options<input value={fieldOptions} onChange={e => setFieldOptions(e.target.value)} placeholder="Small, Medium, Large (comma separated)"/></label>}
        <button className="merchant-config-add" onClick={addField} disabled={config.custom_fields.length >= 30}><Plus size={16}/> Add field</button>
      </div>
      <div className="merchant-config-list">
        {config.custom_fields.length === 0 ? <p className="merchant-config-empty">No custom fields yet. Add details such as order ID, SKU, item count or handling instructions.</p> : config.custom_fields.map((field, index) => <div className="merchant-config-row" key={field.key}>
          <div className="merchant-config-row-main"><strong>{field.label}</strong><small>{field.key} · {field.field_type}{field.options.length ? " · " + field.options.join(", ") : ""}</small></div>
          <label className="merchant-config-required"><input type="checkbox" checked={field.required} onChange={e => update({ custom_fields: config.custom_fields.map((item, i) => i === index ? { ...item, required: e.target.checked } : item) })}/> Required</label>
          <button className="merchant-config-icon-button" aria-label={"Remove " + field.label} onClick={() => update({ custom_fields: config.custom_fields.filter((_, i) => i !== index) })}><Trash2 size={16}/></button>
        </div>)}
      </div>
    </section>

    <section className="merchant-config-section">
      <div className="merchant-config-section-heading"><div className="merchant-config-section-icon"><Package size={19}/></div><div><h2>Product categories</h2><p>Organize the kinds of products and goods your business ships.</p></div><span className="merchant-config-count">{config.product_categories.length}/50</span></div>
      <div className="merchant-config-inline-form category-form"><label>New category<input value={category} onChange={e => setCategory(e.target.value)} placeholder="e.g. Apparel, Electronics, Documents"/></label><button className="merchant-config-add" onClick={addCategory} disabled={config.product_categories.length >= 50}><Plus size={16}/> Add category</button></div>
      <div className="merchant-config-chips">{config.product_categories.length ? config.product_categories.map(item => <span className="merchant-config-chip" key={item}>{item}<button aria-label={"Remove " + item} onClick={() => update({ product_categories: config.product_categories.filter(value => value !== item) })}>×</button></span>) : <p className="merchant-config-empty">No categories added. You can start with the categories your business uses most.</p>}</div>
    </section>

    <section className="merchant-config-section">
      <div className="merchant-config-section-heading"><div className="merchant-config-section-icon"><MapPin size={19}/></div><div><h2>Business locations</h2><p>Save multiple warehouses, stores or pickup addresses and choose a default location.</p></div><span className="merchant-config-count">{config.locations.length}/10</span></div>
      <div className="merchant-config-inline-form location-form">
        <label>Location name<input value={location.name} onChange={e => setLocation(v => ({ ...v, name: e.target.value }))} placeholder="Main warehouse"/></label>
        <label>Address<input value={location.address} onChange={e => setLocation(v => ({ ...v, address: e.target.value }))} placeholder="Street and building"/></label>
        <label>City<input value={location.city} onChange={e => setLocation(v => ({ ...v, city: e.target.value }))} placeholder="City"/></label>
        <label>State<input value={location.state} onChange={e => setLocation(v => ({ ...v, state: e.target.value }))} placeholder="State"/></label>
        <label>PIN code<input value={location.pincode} onChange={e => setLocation(v => ({ ...v, pincode: e.target.value.replace(/\D/g, "").slice(0, 6) }))} placeholder="6-digit PIN"/></label>
        <button className="merchant-config-add" onClick={addLocation} disabled={config.locations.length >= 10}><Plus size={16}/> Add location</button>
      </div>
      <div className="merchant-config-list">
        {config.locations.length === 0 ? <p className="merchant-config-empty">No additional locations. Your approved onboarding pickup address remains available to the existing pickup workflow.</p> : config.locations.map((item, index) => <div className="merchant-config-row" key={item.name + item.pincode}>
          <div className="merchant-config-row-main"><strong>{item.name} {item.is_default && <span className="merchant-config-default">Default</span>}</strong><small>{item.address}, {item.city}, {item.state} · {item.pincode}</small></div>
          {!item.is_default && <button className="merchant-config-text-button" onClick={() => setDefaultLocation(index)}>Make default</button>}
          <button className="merchant-config-icon-button" aria-label={"Remove " + item.name} onClick={() => { const next = config.locations.filter((_, i) => i !== index); if (item.is_default && next.length) next[0] = { ...next[0], is_default: true }; update({ locations: next }); }}><Trash2 size={16}/></button>
        </div>)}
      </div>
    </section>

    <section className="merchant-config-section">
      <div className="merchant-config-section-heading"><div className="merchant-config-section-icon"><Package size={19}/></div><div><h2>Service preferences</h2><p>Choose the services you want to use when available for your account and delivery area.</p></div></div>
      <div className="merchant-config-services">{SERVICES.map(([key, label, description]) => <label className="merchant-config-service" key={key}><input type="checkbox" checked={config.enabled_services.includes(key)} disabled={key === "standard_delivery"} onChange={e => update({ enabled_services: e.target.checked ? [...config.enabled_services, key] : config.enabled_services.filter(value => value !== key) })}/><span><strong>{label}</strong><small>{description}</small></span></label>)}</div>
      <p className="merchant-config-footnote">Service selection records your preferences. Actual availability depends on TimeDrop operations, service coverage and account eligibility.</p>
    </section>

    <section className="merchant-config-section">
      <div className="merchant-config-section-heading"><div className="merchant-config-section-icon"><Settings2 size={19}/></div><div><h2>Workspace preferences</h2><p>Set default package and notification preferences.</p></div></div>
      <div className="merchant-config-preferences">
        <label>Default package type<select value={config.preferences.default_package_type} onChange={e => update({ preferences: { ...config.preferences, default_package_type: e.target.value as MerchantWorkspaceConfig["preferences"]["default_package_type"] } })}><option value="parcel">Parcel</option><option value="document">Document</option><option value="box">Box</option><option value="pallet">Pallet</option></select></label>
        <label className="merchant-config-toggle"><input type="checkbox" checked={config.preferences.email_updates} onChange={e => update({ preferences: { ...config.preferences, email_updates: e.target.checked } })}/> Email updates</label>
        <label className="merchant-config-toggle"><input type="checkbox" checked={config.preferences.sms_updates} onChange={e => update({ preferences: { ...config.preferences, sms_updates: e.target.checked } })}/> SMS updates</label>
      </div>
    </section>
    <footer className="merchant-config-footer"><span>Changes are saved to your merchant account.</span><button className="merchant-config-save" onClick={() => void save()} disabled={saving}><Save size={16}/>{saving ? "Saving…" : "Save workspace"}</button></footer>
  </div>;
}
