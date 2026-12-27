import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

const API = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

async function get(path) {
  const response = await fetch(`${API}${path}`);
  if (!response.ok) throw new Error(`Request failed: ${response.status}`);
  return response.json();
}

const demoSummary = { open_alerts: 1, critical_alerts: 1, unread_notifications: 1, open_work_orders: 1, assets_with_alerts: 1 };
const demoNotifications = [{ notification_id: 'demo-1', title: 'CRITICAL transport risk', message: 'Abnormal vibration: BUS-DASH-001. Inspect rotating and structural components.', severity: 'critical', is_read: false, created_at: new Date().toISOString() }];
const demoOrders = [{ work_order_id: 'demo-wo-1', asset_code: 'BUS-DASH-001', priority: 'urgent', description: 'Inspect rotating and structural components', assigned_team: 'fleet-maintenance', status: 'planned' }];

function Metric({ label, value, tone = '' }) {
  return <div className={`metric ${tone}`}><span>{label}</span><strong>{value}</strong></div>;
}

function App() {
  const [summary, setSummary] = useState({});
  const [notifications, setNotifications] = useState([]);
  const [orders, setOrders] = useState([]);
  const [error, setError] = useState('');

  async function refresh() {
    try {
      if (window.location.hostname.endsWith('github.io')) {
        throw new Error('Public static demo mode');
      }
      const [nextSummary, nextNotifications, nextOrders] = await Promise.all([
        get('/dashboard/summary'),
        get('/notifications'),
        get('/maintenance/work-orders'),
      ]);
      setSummary(nextSummary);
      setNotifications(nextNotifications);
      setOrders(nextOrders);
      setError('');
    } catch (err) {
      setSummary(demoSummary);
      setNotifications(demoNotifications);
      setOrders(demoOrders);
      setError('API unavailable — showing labeled demo output');
    }
  }

  async function markRead(id) {
    await fetch(`${API}/notifications/${id}/read`, { method: 'POST' });
    refresh();
  }

  useEffect(() => { refresh(); const timer = setInterval(refresh, 10000); return () => clearInterval(timer); }, []);

  return <main>
    <header><div><p className="eyebrow">TRANSPORT OPERATIONS</p><h1>Failure Detection Dashboard</h1><p className="subtle">Live risk, in-app notifications, and maintenance response</p></div><button onClick={refresh}>Refresh</button></header>
    {error && <div className="error">API unavailable: {error}</div>}
    <section className="metrics">
      <Metric label="Open alerts" value={summary.open_alerts ?? '-'} />
      <Metric label="Critical alerts" value={summary.critical_alerts ?? '-'} tone="critical" />
      <Metric label="Unread notifications" value={summary.unread_notifications ?? '-'} tone="warning" />
      <Metric label="Open work orders" value={summary.open_work_orders ?? '-'} />
    </section>
    <section className="grid">
      <article className="panel"><div className="panel-title"><h2>Notifications</h2><span>{notifications.length} total</span></div>
        {notifications.length === 0 ? <p className="empty">No notifications.</p> : notifications.map(item => <div className={`notification ${item.is_read ? 'read' : ''}`} key={item.notification_id}><div><span className={`badge ${item.severity}`}>{item.severity}</span><h3>{item.title}</h3><p>{item.message}</p><small>{new Date(item.created_at).toLocaleString()}</small></div>{!item.is_read && <button className="secondary" onClick={() => markRead(item.notification_id)}>Mark read</button>}</div>)}
      </article>
      <article className="panel"><div className="panel-title"><h2>Maintenance queue</h2><span>{orders.length} total</span></div>
        {orders.length === 0 ? <p className="empty">No work orders.</p> : orders.map(order => <div className="order" key={order.work_order_id}><div><span className={`badge ${order.priority}`}>{order.priority}</span><h3>{order.asset_code}</h3><p>{order.description}</p><small>{order.assigned_team || 'Unassigned'} · {order.status}</small></div></div>)}
      </article>
    </section>
  </main>;
}

createRoot(document.getElementById('root')).render(<App />);
