/**
 * MONETA — Персональный финансовый планировщик на базе Telegram Mini App
 * Клиентский скрипт (Vanilla JS)
 */

class MonetaApp {
  constructor() {
    this.apiBase = window.location.origin; // Если SPA на одном сервере с FastAPI
    this.tg = window.Telegram?.WebApp;
    this.initData = this.tg?.initData || "";
    this.user = this.tg?.initDataUnsafe?.user || { id: 100001, first_name: "Пользователь" };
    this.currentPeriod = "month";
    this.categoryChart = null;

    this.expenseCategories = [
      "Питание", "Транспорт", "Жильё", "Связь", "Образование",
      "Здоровье", "Развлечения", "Покупки", "Прочее"
    ];
    this.incomeCategories = [
      "Основная работа", "Подработка", "Стипендия", "Подарки", "Продажа вещей", "Прочее"
    ];

    this.goalsCache = [];
  }

  init() {
    // Сообщаем Telegram о готовности WebApp
    if (this.tg) {
      this.tg.ready();
      this.tg.expand();
      document.body.classList.add("telegram-theme");
    }

    const userName = this.user.first_name || "Пользователь";
    const badge = document.getElementById("user-badge");
    if (badge) badge.innerText = `🇰🇬 ${userName}`;

    // Ставим сегодняшнюю дату в форму операций и цели по умолчанию (+6 месяцев)
    const todayStr = new Date().toISOString().split("T")[0];
    const txDate = document.getElementById("tx-date");
    if (txDate) txDate.value = todayStr;

    const futureDate = new Date();
    futureDate.setMonth(futureDate.getMonth() + 6);
    const goalTargetDate = document.getElementById("goal-target-date");
    if (goalTargetDate) goalTargetDate.value = futureDate.toISOString().split("T")[0];

    // Загружаем данные для главного экрана
    this.loadDashboard();
  }

  // Заголовки для каждого запроса к API
  getHeaders() {
    const headers = {
      "Content-Type": "application/json",
      "ngrok-skip-browser-warning": "true"
    };
    if (this.initData) {
      headers["X-Telegram-Init-Data"] = this.initData;
    } else {
      // Dev header для тестирования вне Telegram
      headers["X-Dev-Telegram-User-Id"] = String(this.user.id);
    }
    return headers;
  }

  formatMoney(num) {
    const val = Math.round(Number(num) || 0);
    return val.toLocaleString("ru-RU") + " сом";
  }

  // ================= НАВИГАЦИЯ =================
  switchTab(tabName) {
    document.querySelectorAll(".view-section").forEach(sec => sec.style.display = "none");
    document.querySelectorAll(".tab-btn").forEach(btn => btn.classList.remove("active"));

    const targetView = document.getElementById(`view-${tabName}`);
    if (targetView) targetView.style.display = "block";

    const activeIndex = { home: 0, operations: 1, goals: 2, analytics: 3 }[tabName] ?? 0;
    const tabBtns = document.querySelectorAll(".tab-btn");
    if (tabBtns[activeIndex]) tabBtns[activeIndex].classList.add("active");

    if (tabName === "home") this.loadDashboard();
    if (tabName === "operations") this.loadTransactions();
    if (tabName === "goals") {
      this.loadGoals();
      this.loadLaptops();
    }
    if (tabName === "analytics") this.loadAnalytics("month");
  }

  switchGoalsSubtab(subtab) {
    const myGoalsView = document.getElementById("goals-subtab-content-my-goals");
    const laptopsView = document.getElementById("goals-subtab-content-laptops");
    const tabBtnGoals = document.getElementById("subtab-my-goals");
    const tabBtnLaptops = document.getElementById("subtab-laptops");

    if (subtab === "my-goals") {
      myGoalsView.style.display = "block";
      laptopsView.style.display = "none";
      tabBtnGoals.classList.add("active");
      tabBtnLaptops.classList.remove("active");
      this.loadGoals();
    } else {
      myGoalsView.style.display = "none";
      laptopsView.style.display = "block";
      tabBtnGoals.classList.remove("active");
      tabBtnLaptops.classList.add("active");
      this.loadLaptops();
    }
  }

  // ================= МОДАЛЬНЫЕ ОКНА =================
  openModal(modalId, param = null) {
    const modal = document.getElementById(modalId);
    if (!modal) return;

    if (modalId === "modal-add-tx") {
      const type = param || "expense";
      document.getElementById("tx-type").value = type;
      this.onTxTypeChanged(type);
      document.getElementById("modal-tx-title").innerText = (type === "expense") ? "Добавить расход" : "Добавить доход";
      document.getElementById("tx-amount").value = "";
      document.getElementById("tx-note").value = "";
    }

    if (modalId === "modal-budget") {
      this.loadBudgetForEdit();
    }

    modal.classList.add("active");
  }

  closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.remove("active");
  }

  onTxTypeChanged(type) {
    const select = document.getElementById("tx-category");
    select.innerHTML = "";
    const list = (type === "income") ? this.incomeCategories : this.expenseCategories;
    list.forEach(cat => {
      const opt = document.createElement("option");
      opt.value = cat;
      opt.innerText = cat;
      select.appendChild(opt);
    });
  }

  // ================= 1. ГЛАВНЫЙ ЭКРАН =================
  async loadDashboard() {
    try {
      const res = await fetch(`${this.apiBase}/api/analytics/dashboard`, {
        headers: this.getHeaders()
      });
      if (!res.ok) throw new Error("Ошибка загрузки сводки");
      const data = await res.json();

      // Баланс
      document.getElementById("home-balance").innerText = this.formatMoney(data.balance);
      document.getElementById("home-month-income").innerText = "+" + this.formatMoney(data.month_income);
      document.getElementById("home-month-expense").innerText = "-" + this.formatMoney(data.month_expense);

      // Бюджет
      document.getElementById("budget-spent-txt").innerText = this.formatMoney(data.month_expense);
      document.getElementById("budget-limit-txt").innerText = this.formatMoney(data.monthly_limit);
      document.getElementById("budget-available-txt").innerText = this.formatMoney(data.available_budget);

      const limit = Number(data.monthly_limit) || 1;
      const spent = Number(data.month_expense) || 0;
      const pct = Math.min(100, Math.round((spent / limit) * 100));

      const bar = document.getElementById("budget-progress-bar");
      bar.style.width = `${pct}%`;
      bar.className = "progress-bar-fill";
      if (pct >= 100) bar.classList.add("exceeded");
      else if (pct >= 80) bar.classList.add("warning");

      // Баннер предупреждения
      const alertContainer = document.getElementById("global-alert-container");
      alertContainer.innerHTML = "";
      if (pct > 100) {
        alertContainer.innerHTML = `
          <div class="alert-banner danger">
            ⚠️ Месячный лимит расходов превышен на ${this.formatMoney(spent - limit)}! Рекомендуется пересмотреть необязательные траты.
          </div>
        `;
      } else if (pct >= 80) {
        alertContainer.innerHTML = `
          <div class="alert-banner">
            ⚡ Внимание: использовано ${pct}% запланированного бюджета.
          </div>
        `;
      }

      // Цели на главной
      const goalsContainer = document.getElementById("home-goals-list");
      goalsContainer.innerHTML = "";
      if (data.goals && data.goals.length > 0) {
        data.goals.forEach(g => {
          goalsContainer.appendChild(this.renderGoalCard(g, true));
        });
      } else {
        goalsContainer.innerHTML = `
          <div class="empty-state">
            <div class="icon">🎯</div>
            <p>У вас пока нет активных целей накопления.</p>
            <button class="btn btn-sm" onclick="app.openModal('modal-add-goal')">Создать цель</button>
          </div>
        `;
      }

      // Последние операции
      const recentContainer = document.getElementById("home-recent-txs");
      recentContainer.innerHTML = "";
      if (data.recent_transactions && data.recent_transactions.length > 0) {
        data.recent_transactions.forEach(tx => {
          recentContainer.appendChild(this.renderTransactionRow(tx));
        });
      } else {
        recentContainer.innerHTML = `<div style="text-align: center; color: var(--text-muted); font-size: 13px; padding: 10px;">Нет операций за последнее время</div>`;
      }
    } catch (err) {
      console.error(err);
    }
  }

  // ================= 2. ОПЕРАЦИИ =================
  async loadTransactions(period = "month", type = null) {
    this.currentPeriod = period;
    let url = `${this.apiBase}/api/transactions?period=${period}`;
    if (type) url += `&type=${type}`;

    try {
      const res = await fetch(url, { headers: this.getHeaders() });
      if (!res.ok) throw new Error("Ошибка загрузки операций");
      const list = await res.json();

      const container = document.getElementById("operations-list");
      container.innerHTML = "";

      if (list.length === 0) {
        container.innerHTML = `
          <div class="empty-state">
            <div class="icon">📝</div>
            <p>Нет операций за выбранный период.</p>
          </div>
        `;
        return;
      }

      list.forEach(tx => {
        container.appendChild(this.renderTransactionRow(tx, true));
      });
    } catch (err) {
      console.error(err);
    }
  }

  filterTransactionsPeriod(period, btn) {
    document.querySelectorAll(".pill-tabs .pill-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    const type = document.getElementById("filter-tx-type").value;
    this.loadTransactions(period, type);
  }

  filterTransactionsType(type) {
    this.loadTransactions(this.currentPeriod, type);
  }

  renderTransactionRow(tx, allowDelete = false) {
    const row = document.createElement("div");
    row.className = "transaction-item";

    const isExpense = tx.type === "expense";
    const sign = isExpense ? "-" : "+";
    const icon = isExpense ? "💸" : "💰";

    row.innerHTML = `
      <div class="tx-left">
        <div class="tx-icon">${icon}</div>
        <div>
          <div class="tx-title">${tx.category}</div>
          <div class="tx-meta">${tx.occurred_at} ${tx.note ? `• ${tx.note}` : ""}</div>
        </div>
      </div>
      <div style="display: flex; align-items: center; gap: 10px;">
        <div class="tx-amount ${isExpense ? 'expense' : 'income'}">
          ${sign}${this.formatMoney(tx.amount)}
        </div>
        ${allowDelete ? `<button class="btn btn-secondary btn-sm" style="padding: 2px 6px; font-size: 11px;" onclick="app.deleteTransaction(${tx.id})">✕</button>` : ""}
      </div>
    `;
    return row;
  }

  async handleCreateTransaction(event) {
    event.preventDefault();
    const type = document.getElementById("tx-type").value;
    const amount = parseFloat(document.getElementById("tx-amount").value);
    const category = document.getElementById("tx-category").value;
    const occurred_at = document.getElementById("tx-date").value;
    const note = document.getElementById("tx-note").value;

    try {
      const res = await fetch(`${this.apiBase}/api/transactions`, {
        method: "POST",
        headers: this.getHeaders(),
        body: JSON.stringify({ type, amount, category, occurred_at, note })
      });
      if (!res.ok) {
        const errJson = await res.json().catch(() => null);
        const detail = errJson?.detail || "Не удалось сохранить операцию";
        throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      }

      this.closeModal("modal-add-tx");
      this.loadDashboard();
      this.loadTransactions(this.currentPeriod);
    } catch (err) {
      alert("Ошибка: " + err.message);
    }
  }

  async deleteTransaction(txId) {
    if (!confirm("Вы действительно хотите удалить эту операцию?")) return;

    try {
      const res = await fetch(`${this.apiBase}/api/transactions/${txId}`, {
        method: "DELETE",
        headers: this.getHeaders()
      });
      if (!res.ok) throw new Error("Не удалось удалить операцию");
      this.loadTransactions(this.currentPeriod);
      this.loadDashboard();
    } catch (err) {
      alert("Ошибка удаления: " + err.message);
    }
  }

  // ================= 3. ЦЕЛИ =================
  async loadGoals() {
    try {
      const res = await fetch(`${this.apiBase}/api/goals`, { headers: this.getHeaders() });
      if (!res.ok) throw new Error("Ошибка загрузки целей");
      const goals = await res.json();
      this.goalsCache = goals;

      const container = document.getElementById("goals-full-list");
      container.innerHTML = "";

      if (goals.length === 0) {
        container.innerHTML = `
          <div class="empty-state">
            <div class="icon">🎯</div>
            <p>У вас пока нет целей накопления. Создайте свою цель или выберите товар в каталоге Бишкека!</p>
            <button class="btn btn-sm" onclick="app.switchGoalsSubtab('laptops')">Подобрать товар</button>
          </div>
        `;
        return;
      }

      goals.forEach(g => {
        container.appendChild(this.renderGoalCard(g, false));
      });
    } catch (err) {
      console.error(err);
    }
  }

  renderGoalCard(goal, isCompact = false) {
    const card = document.createElement("div");
    card.className = "goal-card";

    const remaining = Number(goal.remaining_amount) || 0;
    const pct = goal.progress_percentage || 0;

    let deficitBadge = "";
    if (!goal.is_feasible) {
      deficitBadge = `<div class="alert-banner" style="margin-top: 8px; font-size: 11px; padding: 4px 8px;">⚠️ Дефицит бюджета: план требует ${this.formatMoney(goal.required_weekly_contribution)}/нед.</div>`;
    }

    card.innerHTML = `
      <div class="goal-header">
        <div>
          <div class="goal-title">${goal.title}</div>
          <div style="font-size: 12px; color: var(--text-muted); margin-top: 2px;">
            Цель: <strong>${this.formatMoney(goal.target_amount)}</strong> • До: ${goal.target_date} (${goal.weeks_left} нед.)
          </div>
        </div>
        <span class="goal-badge">${pct}%</span>
      </div>

      <div class="progress-bar-bg">
        <div class="progress-bar-fill" style="width: ${pct}%;"></div>
      </div>

      <div class="goal-numbers">
        <span>Накоплено: <strong style="color: var(--accent-color);">${this.formatMoney(goal.saved_amount)}</strong></span>
        <span>Осталось: <strong>${this.formatMoney(remaining)}</strong></span>
      </div>

      ${deficitBadge}

      ${!isCompact ? `
        <div class="goal-actions">
          <button class="btn btn-sm btn-success" onclick="app.openContributeModal(${goal.id})">💰 Внести взнос</button>
          <button class="btn btn-sm btn-secondary" onclick="app.openScenariosModal(${goal.id})">📊 Сценарии</button>
          <button class="btn btn-sm btn-secondary" style="color: var(--danger-color);" onclick="app.deleteGoal(${goal.id})">🗑️</button>
        </div>
      ` : ""}
    `;
    return card;
  }

  openContributeModal(goalId) {
    document.getElementById("contribute-goal-id").value = goalId;
    document.getElementById("contribute-amount").value = "";
    document.getElementById("contribute-note").value = "";
    this.openModal("modal-contribute-goal");
  }

  async handleContributeGoal(event) {
    event.preventDefault();
    const goalId = document.getElementById("contribute-goal-id").value;
    const amount = parseFloat(document.getElementById("contribute-amount").value);
    const note = document.getElementById("contribute-note").value;

    try {
      const res = await fetch(`${this.apiBase}/api/goals/${goalId}/contribute`, {
        method: "POST",
        headers: this.getHeaders(),
        body: JSON.stringify({ amount, note })
      });
      if (!res.ok) throw new Error("Не удалось внести вклад");

      this.closeModal("modal-contribute-goal");
      this.loadGoals();
      this.loadDashboard();
    } catch (err) {
      alert("Ошибка: " + err.message);
    }
  }

  openScenariosModal(goalId) {
    const goal = this.goalsCache.find(g => g.id === goalId);
    if (!goal) return;

    document.getElementById("scenarios-modal-title").innerText = `Сценарии: ${goal.title}`;
    const container = document.getElementById("scenarios-container");
    container.innerHTML = "";

    if (!goal.scenarios || goal.scenarios.length === 0) {
      container.innerHTML = `<p style="color: var(--text-muted); font-size: 13px;">Нет доступных сценариев.</p>`;
    } else {
      goal.scenarios.forEach(sc => {
        const box = document.createElement("div");
        box.className = "scenario-box";

        const badgeClass = sc.is_feasible ? "ok" : "bad";
        const badgeText = sc.is_feasible ? "Достижимо" : "Дефицит бюджета";

        box.innerHTML = `
          <div class="scenario-header">
            <span class="scenario-title">${sc.name}</span>
            <span class="scenario-badge ${badgeClass}">${badgeText}</span>
          </div>
          <div class="scenario-body">${sc.description}</div>
          <div class="scenario-metrics">
            <div>Взнос: ${this.formatMoney(sc.weekly_contribution)}/нед (${this.formatMoney(sc.monthly_contribution)}/мес)</div>
            <div>Срок: ~${sc.projected_weeks} нед</div>
          </div>
          <div style="font-size: 11px; color: var(--text-muted); margin-top: 4px;">
            Остаток на жизнь: ${this.formatMoney(sc.discretionary_left_per_week)}/нед • Дата: ${sc.estimated_completion_date}
          </div>
          ${sc.warning_message ? `<div style="color: var(--danger-color); font-size: 11px; margin-top: 4px;">⚠️ ${sc.warning_message}</div>` : ""}
        `;
        container.appendChild(box);
      });
    }

    this.openModal("modal-goal-scenarios");
  }

  async handleCreateGoal(event) {
    event.preventDefault();
    const title = document.getElementById("goal-title").value;
    const target_amount = parseFloat(document.getElementById("goal-target-amount").value);
    const saved_amount = parseFloat(document.getElementById("goal-saved-amount").value) || 0;
    const target_date = document.getElementById("goal-target-date").value;
    const priority = document.getElementById("goal-priority").value;
    const productIdRaw = document.getElementById("goal-product-id").value;
    const product_offer_id = productIdRaw ? parseInt(productIdRaw) : null;

    try {
      const res = await fetch(`${this.apiBase}/api/goals`, {
        method: "POST",
        headers: this.getHeaders(),
        body: JSON.stringify({
          title, target_amount, saved_amount, target_date, priority, product_offer_id
        })
      });
      if (!res.ok) {
        const errJson = await res.json().catch(() => null);
        const detail = errJson?.detail || "Не удалось создать цель";
        throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      }

      this.closeModal("modal-add-goal");
      document.getElementById("goal-product-id").value = "";
      this.switchGoalsSubtab("my-goals");
      this.loadDashboard();
    } catch (err) {
      alert("Ошибка создания цели: " + err.message);
    }
  }

  async deleteGoal(goalId) {
    if (!confirm("Удалить эту финансовую цель?")) return;
    try {
      const res = await fetch(`${this.apiBase}/api/goals/${goalId}`, {
        method: "DELETE",
        headers: this.getHeaders()
      });
      if (!res.ok) throw new Error("Не удалось удалить цель");
      this.loadGoals();
      this.loadDashboard();
    } catch (err) {
      alert("Ошибка удаления: " + err.message);
    }
  }

  // ================= 4. НОУТБУКИ В БИШКЕКЕ =================
  async loadLaptops(query = "", store = "") {
    let url = `${this.apiBase}/api/products/laptops?`;
    if (query) url += `q=${encodeURIComponent(query)}&`;
    if (store) url += `source_name=${encodeURIComponent(store)}&`;

    try {
      const res = await fetch(url, { headers: this.getHeaders() });
      if (!res.ok) throw new Error("Ошибка загрузки каталога товаров");
      const laptops = await res.json();

      const container = document.getElementById("laptops-catalog-list");
      container.innerHTML = "";

      if (laptops.length === 0) {
        container.innerHTML = `<div class="empty-state"><p>Товары по вашему запросу не найдены.</p></div>`;
        return;
      }

      laptops.forEach(lap => {
        const card = document.createElement("div");
        card.className = "product-card";

        const checkedDate = new Date(lap.checked_at).toLocaleDateString("ru-RU");

        card.innerHTML = `
          <div style="display: flex; justify-content: space-between; align-items: center;">
            <span class="product-store">${lap.source_name}</span>
            <span class="product-meta">Проверено: ${checkedDate}</span>
          </div>
          <div class="product-title">${lap.title}</div>
          <div class="product-specs">${lap.specs || ""}</div>
          <div class="product-footer">
            <div class="product-price">${this.formatMoney(lap.price)}</div>
            <div style="display: flex; gap: 8px;">
              <a href="${lap.product_url}" target="_blank" class="btn btn-secondary btn-sm" style="text-decoration: none;">Магазин ↗</a>
              <button class="btn btn-sm btn-success" onclick="app.setLaptopAsGoal(${lap.id}, '${escape(lap.title)}', ${lap.price})">🎯 Накопить</button>
            </div>
          </div>
        `;
        container.appendChild(card);
      });
    } catch (err) {
      console.error(err);
    }
  }

  searchLaptops(query) {
    const store = document.getElementById("laptop-store-filter").value;
    this.loadLaptops(query, store);
  }

  filterLaptopStore(store) {
    const query = document.getElementById("laptop-search-input").value;
    this.loadLaptops(query, store);
  }

  setLaptopAsGoal(productId, titleEscaped, price) {
    const title = unescape(titleEscaped);
    document.getElementById("goal-product-id").value = productId;
    document.getElementById("goal-title").value = title;
    document.getElementById("goal-target-amount").value = price;
    document.getElementById("goal-saved-amount").value = "0";

    this.openModal("modal-add-goal");
  }

  // ================= 5. БЮДЖЕТ =================
  async loadBudgetForEdit() {
    try {
      const res = await fetch(`${this.apiBase}/api/budgets/current`, { headers: this.getHeaders() });
      if (!res.ok) return;
      const b = await res.json();
      document.getElementById("budget-limit-input").value = b.limit_amount || 30000;
      document.getElementById("budget-mandatory-input").value = b.mandatory_expenses || 10000;
      document.getElementById("budget-reserve-input").value = b.reserve_amount || 5000;
    } catch (err) {
      console.error(err);
    }
  }

  async handleSaveBudget(event) {
    event.preventDefault();
    const limit_amount = parseFloat(document.getElementById("budget-limit-input").value);
    const mandatory_expenses = parseFloat(document.getElementById("budget-mandatory-input").value);
    const reserve_amount = parseFloat(document.getElementById("budget-reserve-input").value);

    try {
      const res = await fetch(`${this.apiBase}/api/budgets`, {
        method: "POST",
        headers: this.getHeaders(),
        body: JSON.stringify({
          period_type: "monthly",
          limit_amount,
          mandatory_expenses,
          reserve_amount
        })
      });
      if (!res.ok) {
        const errJson = await res.json().catch(() => null);
        const detail = errJson?.detail || "Не удалось обновить бюджет";
        throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      }

      this.closeModal("modal-budget");
      this.loadDashboard();
    } catch (err) {
      alert("Ошибка: " + err.message);
    }
  }

  // ================= 6. АНАЛИТИКА =================
  async loadAnalytics(period = "month", btn = null) {
    if (btn) {
      document.querySelectorAll("#view-analytics .pill-tab").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
    }

    try {
      const res = await fetch(`${this.apiBase}/api/analytics/summary?period=${period}`, {
        headers: this.getHeaders()
      });
      if (!res.ok) throw new Error("Ошибка загрузки аналитики");
      const data = await res.json();

      document.getElementById("analytics-income").innerText = "+" + this.formatMoney(data.total_income);
      document.getElementById("analytics-expense").innerText = "-" + this.formatMoney(data.total_expense);
      document.getElementById("analytics-net").innerText = this.formatMoney(data.net_savings);
      document.getElementById("analytics-goals-saved").innerText = this.formatMoney(data.total_saved_in_goals);

      // Список категорий
      const catContainer = document.getElementById("analytics-category-list");
      catContainer.innerHTML = "";

      const labels = [];
      const values = [];
      const colors = ["#f85149", "#d29922", "#388bfd", "#2ea043", "#a371f7", "#db61a2", "#79c0ff", "#56d364", "#8b949e"];

      if (data.categories.length === 0) {
        catContainer.innerHTML = `<div class="empty-state"><p>В выбранном периоде расходов нет.</p></div>`;
      } else {
        data.categories.forEach((c, idx) => {
          labels.push(c.category);
          values.push(Number(c.amount));

          const row = document.createElement("div");
          row.style.cssText = "display: flex; justify-content: space-between; align-items: center; padding: 6px 0; border-bottom: 1px solid rgba(255,255,255,0.05); font-size: 13px;";
          row.innerHTML = `
            <div style="display: flex; align-items: center; gap: 8px;">
              <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: ${colors[idx % colors.length]};"></span>
              <span>${c.category}</span>
            </div>
            <div>
              <strong>${this.formatMoney(c.amount)}</strong>
              <span style="color: var(--text-muted); font-size: 11px; margin-left: 4px;">(${c.percentage}%)</span>
            </div>
          `;
          catContainer.appendChild(row);
        });
      }

      // Построение диаграммы Chart.js
      this.renderCategoryChart(labels, values, colors);
    } catch (err) {
      console.error(err);
    }
  }

  renderCategoryChart(labels, values, colors) {
    const ctx = document.getElementById("categoryChart")?.getContext("2d");
    if (!ctx) return;

    if (this.categoryChart) {
      this.categoryChart.destroy();
    }

    if (values.length === 0) {
      return;
    }

    this.categoryChart = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: labels,
        datasets: [{
          data: values,
          backgroundColor: colors.slice(0, values.length),
          borderWidth: 2,
          borderColor: "#1c1e24"
        }]
      },
      options: {
        responsive: true,
        plugins: {
          legend: { display: false }
        },
        cutout: "65%"
      }
    });
  }
}

// Запуск приложения
const app = new MonetaApp();
window.app = app;

// Немедленно уведомляем Telegram о готовности, чтобы убрать нативный спиннер загрузки
try {
  if (window.Telegram?.WebApp) {
    window.Telegram.WebApp.ready();
    window.Telegram.WebApp.expand();
  }
} catch (e) {
  console.warn("Telegram WebApp ready error:", e);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => app.init());
} else {
  app.init();
}

