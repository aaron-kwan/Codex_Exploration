"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";

type Budget = {
  id: string;
  name: string;
  icon: string;
  spent: number;
  limit: number;
  color: string;
};

const startingBudgets: Budget[] = [
  { id: "housing", name: "Housing", icon: "⌂", spent: 1580, limit: 1850, color: "#6057dc" },
  { id: "food", name: "Food & dining", icon: "⌄", spent: 512, limit: 650, color: "#e99661" },
  { id: "transport", name: "Transport", icon: "↗", spent: 216, limit: 380, color: "#34a58a" },
  { id: "personal", name: "Personal", icon: "✦", spent: 174, limit: 260, color: "#d66d9d" },
  { id: "bills", name: "Bills & utilities", icon: "◌", spent: 128, limit: 210, color: "#4d93d1" },
];

const transactions = [
  { merchant: "Northstar Market", detail: "Food & dining · Today", amount: -72.48, icon: "N", color: "#f5af58" },
  { merchant: "Solace Coffee", detail: "Food & dining · Today", amount: -5.80, icon: "S", color: "#535353" },
  { merchant: "Metro Transit", detail: "Transport · Yesterday", amount: -24.00, icon: "M", color: "#6b78db" },
  { merchant: "Cedar & Co.", detail: "Personal · Jul 12", amount: -64.00, icon: "C", color: "#c48959" },
];

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

const exactMoney = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
});

export default function Home() {
  const [budgets, setBudgets] = useState<Budget[]>(startingBudgets);
  const [activeNav, setActiveNav] = useState("Overview");
  const [isLoaded, setIsLoaded] = useState(false);
  const [isAdding, setIsAdding] = useState(false);
  const [newName, setNewName] = useState("");
  const [newLimit, setNewLimit] = useState(150);
  const [notice, setNotice] = useState("");
  const [showInsight, setShowInsight] = useState(true);

  useEffect(() => {
    const saved = window.localStorage.getItem("clarity-budgets");
    if (saved) {
      try {
        setBudgets(JSON.parse(saved));
      } catch {
        window.localStorage.removeItem("clarity-budgets");
      }
    }
    setIsLoaded(true);
  }, []);

  useEffect(() => {
    if (isLoaded) window.localStorage.setItem("clarity-budgets", JSON.stringify(budgets));
  }, [budgets, isLoaded]);

  const totals = useMemo(() => {
    const spent = budgets.reduce((sum, budget) => sum + budget.spent, 0);
    const planned = budgets.reduce((sum, budget) => sum + budget.limit, 0);
    return { spent, planned, remaining: planned - spent };
  }, [budgets]);

  const updateLimit = (id: string, value: string) => {
    const limit = Math.max(0, Number(value) || 0);
    setBudgets((current) => current.map((budget) => (budget.id === id ? { ...budget, limit } : budget)));
  };

  const addBudget = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!newName.trim()) return;
    const colors = ["#8d71d7", "#34a58a", "#d66d9d", "#e99661"];
    setBudgets((current) => [
      ...current,
      {
        id: `${newName.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-${Date.now()}`,
        name: newName.trim(),
        icon: "✦",
        spent: 0,
        limit: Math.max(0, Number(newLimit) || 0),
        color: colors[current.length % colors.length],
      },
    ]);
    setNewName("");
    setNewLimit(150);
    setIsAdding(false);
    setNotice("Budget category added");
  };

  const restorePlan = () => {
    setBudgets(startingBudgets);
    setNotice("Restored this month’s suggested plan");
  };

  const savePlan = () => {
    setNotice("Budget changes saved on this device");
  };

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(""), 2800);
    return () => window.clearTimeout(timer);
  }, [notice]);

  return (
    <main className="app-shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <a className="brand" href="#overview" aria-label="Clarity home">
          <span className="brand-mark">C</span>
          <span>clarity</span>
        </a>

        <nav className="nav-list">
          {["Overview", "Spending", "Budgets", "Recurring"].map((item) => (
            <button
              className={`nav-item ${activeNav === item ? "active" : ""}`}
              key={item}
              onClick={() => {
                setActiveNav(item);
                if (item === "Budgets") document.getElementById("budgets")?.scrollIntoView({ behavior: "smooth" });
              }}
            >
              <span className="nav-symbol" aria-hidden="true">
                {item === "Overview" ? "⌁" : item === "Spending" ? "↗" : item === "Budgets" ? "▤" : "↻"}
              </span>
              {item}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <button className="nav-item" onClick={() => setNotice("Settings are ready for your connected account preferences")}> 
            <span className="nav-symbol" aria-hidden="true">⚙</span> Settings
          </button>
          <div className="profile">
            <div className="avatar">AK</div>
            <div><strong>Aaron</strong><span>Personal plan</span></div>
            <span aria-hidden="true">⌄</span>
          </div>
        </div>
      </aside>

      <section className="content" id="overview">
        <header className="topbar">
          <div className="crumb"><span>July 2026</span><button aria-label="Select a different month">⌄</button></div>
          <div className="top-actions">
            <button className="icon-button" aria-label="Notifications" onClick={() => setNotice("You’re all caught up")}>♧</button>
            <button className="profile-dot" aria-label="Open profile">AK</button>
          </div>
        </header>

        <div className="page-intro">
          <div>
            <p className="eyebrow">MONTHLY MONEY CHECK-IN</p>
            <h1>Good morning, Aaron.</h1>
            <p className="subcopy">Here’s how July is shaping up so far.</p>
          </div>
          <button className="primary-button" onClick={() => document.getElementById("budgets")?.scrollIntoView({ behavior: "smooth" })}>
            <span aria-hidden="true">+</span> Customize budgets
          </button>
        </div>

        {showInsight && <section className="insight-card" aria-label="Monthly budget insight">
          <div className="insight-icon">✦</div>
          <div><strong>You’re spending at a comfortable pace.</strong><span>Keep an eye on dining this week to stay on track.</span></div>
          <button aria-label="Dismiss insight" onClick={() => setShowInsight(false)}>×</button>
        </section>}

        <section className="summary-grid" aria-label="July spending summary">
          <article className="summary-card spending-card">
            <p>Spent this month</p>
            <div className="amount-row"><h2>{money.format(totals.spent)}</h2><span className="trend">↓ 8% <em>vs. June</em></span></div>
            <div className="mini-chart" aria-label="Spending trend chart">
              {[36, 44, 39, 55, 48, 68, 58, 76, 70, 87, 80, 100].map((height, index) => <i key={index} style={{ height: `${height}%` }} />)}
            </div>
            <div className="chart-labels"><span>Jul 1</span><span>Today</span></div>
          </article>

          <article className="summary-card remaining-card">
            <div><p>Left to spend</p><h2>{money.format(totals.remaining)}</h2><span>of {money.format(totals.planned)} planned</span></div>
            <div className="donut" style={{ background: `conic-gradient(#655bdc ${(totals.spent / Math.max(totals.planned, 1)) * 360}deg, #eeeefa 0deg)` }}><div><strong>{Math.round((totals.spent / Math.max(totals.planned, 1)) * 100)}%</strong><span>used</span></div></div>
          </article>

          <article className="summary-card cash-card">
            <p>Safe to spend</p>
            <h2>{money.format(Math.max(0, totals.remaining - 540))}</h2>
            <span>after upcoming bills</span>
            <button onClick={() => setNotice("Safe-to-spend includes upcoming bills and your current budgets")}>How this works <span>→</span></button>
          </article>
        </section>

        <div className="section-heading" id="budgets"><div><h2>Your budgets</h2><p>Set a limit that feels right for each part of your life.</p></div><button className="text-button" onClick={restorePlan}>Restore suggested plan</button></div>

        <section className="budget-grid">
          {budgets.map((budget) => {
            const used = budget.limit ? Math.round((budget.spent / budget.limit) * 100) : 0;
            const progress = Math.min(100, used);
            return (
              <article className="budget-card" key={budget.id}>
                <div className="budget-card-top"><span className="category-icon" style={{ color: budget.color, backgroundColor: `${budget.color}18` }}>{budget.icon}</span><button aria-label={`More options for ${budget.name}`} onClick={() => setNotice(`${budget.name} is ready to customize`)}>•••</button></div>
                <h3>{budget.name}</h3>
                <p><strong>{money.format(budget.spent)}</strong> spent</p>
                <div className="progress-track"><span style={{ width: `${progress}%`, background: budget.color }} /></div>
                <div className="budget-card-bottom"><span>{used > 100 ? `${money.format(budget.spent - budget.limit)} over` : `${money.format(budget.limit - budget.spent)} left`}</span><label><span>Budget</span><input aria-label={`${budget.name} budget`} type="number" min="0" value={budget.limit} onChange={(event) => updateLimit(budget.id, event.target.value)} /></label></div>
              </article>
            );
          })}
          {isAdding ? (
            <form className="add-budget-card" onSubmit={addBudget}>
              <p>New budget</p>
              <input autoFocus aria-label="Budget category name" placeholder="e.g. Travel" value={newName} onChange={(event) => setNewName(event.target.value)} />
              <label>Monthly limit<input aria-label="Monthly limit" type="number" min="0" value={newLimit} onChange={(event) => setNewLimit(Number(event.target.value))} /></label>
              <div><button type="button" onClick={() => setIsAdding(false)}>Cancel</button><button type="submit">Add budget</button></div>
            </form>
          ) : (
            <button className="add-budget-card" onClick={() => setIsAdding(true)}><span>+</span><strong>Add a budget</strong><small>Start with a fresh category</small></button>
          )}
        </section>

        <div className="lower-grid">
          <section className="transactions">
            <div className="section-heading compact"><div><h2>Recent activity</h2><p>Latest transactions across your accounts.</p></div><button className="text-button" onClick={() => setNotice("All transactions are available once an account is connected")}>View all</button></div>
            <div className="transaction-list">
              {transactions.map((transaction) => <div className="transaction" key={transaction.merchant}><span className="merchant-icon" style={{ background: transaction.color }}>{transaction.icon}</span><div><strong>{transaction.merchant}</strong><span>{transaction.detail}</span></div><b>{exactMoney.format(transaction.amount)}</b></div>)}
            </div>
          </section>
          <aside className="connection-card"><span className="lock">⌁</span><h3>Connect your accounts</h3><p>Bring in your latest activity to make your plan more accurate.</p><button onClick={() => setNotice("Account connections will appear here when available in your ChatGPT workspace")}>See connection options <span>→</span></button></aside>
        </div>
      </section>

      <footer className="mobile-nav"><button onClick={() => setActiveNav("Overview")} className={activeNav === "Overview" ? "active" : ""}>⌁<span>Overview</span></button><button onClick={() => document.getElementById("budgets")?.scrollIntoView({ behavior: "smooth" })}>▤<span>Budgets</span></button><button onClick={() => setNotice("Recent transactions are displayed above")}>↗<span>Activity</span></button></footer>
      {notice && <div className="toast" role="status">{notice}</div>}
    </main>
  );
}
