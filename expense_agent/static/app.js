// HisabAI Dashboard Controller

let expenses = [];
let selectedExpense = null;
let currentFilter = 'all';

document.addEventListener('DOMContentLoaded', () => {
    // Initial fetches
    fetchExpenses();
    fetchEmailLogs();
    
    // Auto-refresh logs and metrics every 15 seconds to simulate active platform notifications
    setInterval(() => {
        fetchExpenses();
        fetchEmailLogs();
    }, 15000);
    
    // Filter Tab Actions
    document.querySelectorAll('.filter-tab').forEach(tab => {
        tab.addEventListener('click', (e) => {
            document.querySelectorAll('.filter-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            currentFilter = tab.dataset.filter;
            renderExpenseList();
        });
    });

    // Search bar filter with safety check
    const searchInput = document.getElementById('search-input');
    if (searchInput) {
        searchInput.addEventListener('input', () => {
            renderExpenseList();
        });
    }

    // Action Panel Decisions with safety checks
    const btnApprove = document.getElementById('btn-approve');
    if (btnApprove) {
        btnApprove.addEventListener('click', () => handleAction('approve'));
    }
    
    const btnReject = document.getElementById('btn-reject');
    if (btnReject) {
        btnReject.addEventListener('click', () => handleAction('reject'));
    }
});

async function fetchExpenses() {
    try {
        const response = await fetch('/api/expenses');
        if (!response.ok) throw new Error('Failed to load expenses');
        expenses = await response.json();
        
        // Update dashboard KPIs
        updateKPIs();
        
        // Render SVG spending analytics chart
        renderCategoryChart();
        
        // Render Sidebar List
        renderExpenseList();
        
        // Reload selected expense details if loaded
        if (selectedExpense) {
            const updated = expenses.find(e => e.session_id === selectedExpense.session_id);
            if (updated) selectExpense(updated);
        }
    } catch (error) {
        console.error('Error fetching expenses:', error);
        const listContainer = document.getElementById('expense-list');
        if (listContainer) {
            listContainer.innerHTML = `<div class="loading-spinner text-danger">Error: ${error.message}</div>`;
        }
    }
}

async function fetchEmailLogs() {
    try {
        const response = await fetch('/api/notifications/logs');
        if (!response.ok) throw new Error('Failed to load logs');
        const logs = await response.json();
        renderEmailLogs(logs);
    } catch (error) {
        console.error('Error fetching email logs:', error);
        const logEntriesEl = document.getElementById('log-entries');
        if (logEntriesEl) {
            logEntriesEl.innerHTML = `<div class="loading-spinner">No logs recorded yet.</div>`;
        }
    }
}

function updateKPIs() {
    // 1. Total Claims
    const totalEl = document.getElementById('metric-total-claims');
    if (totalEl) totalEl.textContent = expenses.length;
    
    // 2. Compliance Rate (Compliant / Total)
    const complianceRateEl = document.getElementById('metric-compliance-rate');
    if (complianceRateEl) {
        const compliantCount = expenses.filter(e => e.policy_report && e.policy_report.compliant).length;
        const rate = expenses.length > 0 ? Math.round((compliantCount / expenses.length) * 100) : 100;
        complianceRateEl.textContent = `${rate}%`;
    }
    
    // 3. Risk Alerts (Medium + High)
    const riskEl = document.getElementById('metric-active-risk');
    if (riskEl) {
        const riskCount = expenses.filter(e => e.fraud_report && (e.fraud_report.risk_level === 'high' || e.fraud_report.risk_level === 'medium')).length;
        riskEl.textContent = riskCount;
    }
    
    // 4. Savings Realized (Sum of rejected claims)
    const totalSavedEl = document.getElementById('metric-total-saved');
    if (totalSavedEl) {
        const totalSaved = expenses
            .filter(e => e.status === 'rejected')
            .reduce((sum, e) => sum + parseFloat(e.amount || 0), 0.0);
        totalSavedEl.textContent = `$${totalSaved.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    }
}

function renderCategoryChart() {
    const categories = { meals: 0, travel: 0, equipment: 0, software: 0, other: 0 };
    expenses.forEach(e => {
        if (e.status === 'approved' || e.status === 'pending') {
            const cat = e.category.toLowerCase();
            if (categories.hasOwnProperty(cat)) {
                categories[cat] += parseFloat(e.amount);
            } else {
                categories.other += parseFloat(e.amount);
            }
        }
    });

    const maxVal = Math.max(...Object.values(categories), 200); // Base scale 200
    const svgWidth = 320;
    const svgHeight = 150;
    const paddingLeft = 35;
    const paddingBottom = 22;
    const chartHeight = svgHeight - paddingBottom - 15;
    const barWidth = 28;
    const gap = 16;
    
    let svgHtml = `<svg class="chart-svg" viewBox="0 0 ${svgWidth} ${svgHeight}">`;
    
    // Draw Y Axis grid steps
    const gridSteps = 3;
    for (let i = 0; i <= gridSteps; i++) {
        const y = paddingBottom + chartHeight - (chartHeight / gridSteps) * i - 5;
        const val = Math.round((maxVal / gridSteps) * i);
        svgHtml += `
            <line x1="${paddingLeft}" y1="${y}" x2="${svgWidth - 10}" y2="${y}" stroke="rgba(255,255,255,0.04)" stroke-width="1" />
            <text x="${paddingLeft - 8}" y="${y + 3}" fill="#64748b" font-size="8" text-anchor="end" font-family="'Outfit', sans-serif">$${val}</text>
        `;
    }
    
    // Draw Bars
    const catKeys = Object.keys(categories);
    catKeys.forEach((cat, index) => {
        const val = categories[cat];
        const h = (val / maxVal) * chartHeight;
        const x = paddingLeft + gap + (barWidth + gap) * index - 8;
        const y = paddingBottom + chartHeight - h - 5;
        
        svgHtml += `
            <rect class="chart-bar" x="${x}" y="${y}" width="${barWidth}" height="${h}" rx="4" />
            <text class="chart-value-text" x="${x + barWidth/2}" y="${y - 4}">${val > 0 ? '$' + Math.round(val) : ''}</text>
            <text class="chart-text" x="${x + barWidth/2}" y="${paddingBottom + chartHeight + 10}">${cat.toUpperCase()}</text>
        `;
    });
    
    svgHtml += `</svg>`;
    const chartContainer = document.getElementById('chart-container');
    if (chartContainer) {
        chartContainer.innerHTML = svgHtml;
    }
}

function renderExpenseList() {
    const listContainer = document.getElementById('expense-list');
    if (!listContainer) return;
    
    const searchValEl = document.getElementById('search-input');
    const searchVal = searchValEl ? searchValEl.value.toLowerCase() : '';
    
    listContainer.innerHTML = '';
    
    const filtered = expenses.filter(e => {
        if (currentFilter !== 'all' && e.status !== currentFilter) return false;
        
        if (searchVal) {
            const matchSubmitter = e.submitter.toLowerCase().includes(searchVal);
            const matchDesc = e.description.toLowerCase().includes(searchVal);
            const matchCategory = e.category.toLowerCase().includes(searchVal);
            return matchSubmitter || matchDesc || matchCategory;
        }
        
        return true;
    });

    if (filtered.length === 0) {
        listContainer.innerHTML = `<div class="loading-spinner">No claims found.</div>`;
        return;
    }

    filtered.forEach(exp => {
        const card = document.createElement('div');
        card.className = `expense-card ${selectedExpense && selectedExpense.session_id === exp.session_id ? 'active' : ''}`;
        card.dataset.id = exp.session_id;
        
        let fraudBadge = '';
        if (exp.fraud_report && exp.fraud_report.risk_level === 'high') {
            fraudBadge = `<span class="status-badge status-rejected" style="margin-left:5px;"><i class="fa-solid fa-triangle-exclamation"></i> HIGH RISK</span>`;
        }
        
        card.innerHTML = `
            <div class="card-top">
                <span class="card-category">${exp.category}</span>
                <span class="card-amount">$${parseFloat(exp.amount).toFixed(2)}</span>
            </div>
            <div class="card-desc">${exp.description || 'No description'}</div>
            <div class="card-meta">
                <span>${exp.submitter}</span>
                <div>
                    <span class="status-badge status-${exp.status}">${exp.status}</span>
                    ${fraudBadge}
                </div>
            </div>
        `;
        
        card.addEventListener('click', () => {
            document.querySelectorAll('.expense-card').forEach(c => c.classList.remove('active'));
            card.classList.add('active');
            selectExpense(exp);
        });
        
        listContainer.appendChild(card);
    });
}

function renderEmailLogs(logs) {
    const logsContainer = document.getElementById('log-entries');
    if (!logsContainer) return;
    
    logsContainer.innerHTML = '';
    
    if (logs.length === 0) {
        logsContainer.innerHTML = `<div class="loading-spinner">No email dispatches recorded.</div>`;
        return;
    }
    
    logs.forEach(log => {
        const item = document.createElement('div');
        item.className = 'log-entry';
        
        let shortTime = 'Recent';
        if (log.timestamp) {
            try {
                shortTime = log.timestamp.split(' ')[1] || 'Recent';
            } catch (e) {}
        }
        
        item.innerHTML = `
            <div class="log-entry-header">
                <span><i class="fa-solid fa-envelope"></i> TO: ${log.recipient}</span>
                <span>${shortTime}</span>
            </div>
            <div class="log-entry-title">${log.subject}</div>
            <div class="log-entry-body">${stripHTML(log.body)}</div>
        `;
        
        logsContainer.appendChild(item);
    });
}

function stripHTML(html) {
    let doc = new DOMParser().parseFromString(html, 'text/html');
    return doc.body.textContent || doc.body.innerText || "";
}

function selectExpense(exp) {
    selectedExpense = exp;
    
    const welcomeView = document.getElementById('welcome-view');
    if (welcomeView) welcomeView.classList.add('hidden');
    
    const detailView = document.getElementById('detail-view');
    if (detailView) detailView.classList.remove('hidden');
    
    const categoryEl = document.getElementById('detail-category');
    if (categoryEl) categoryEl.textContent = exp.category;
    
    const submitterEl = document.getElementById('detail-submitter');
    if (submitterEl) submitterEl.textContent = exp.submitter;
    
    const amountEl = document.getElementById('detail-amount');
    if (amountEl) amountEl.textContent = `$${parseFloat(exp.amount).toFixed(2)}`;
    
    const dateEl = document.getElementById('detail-date');
    if (dateEl) dateEl.textContent = exp.date || 'N/A';
    
    const descEl = document.getElementById('detail-description');
    if (descEl) descEl.textContent = exp.description || 'No description provided.';

    // Receipt OCR Section
    const ocrSection = document.getElementById('ocr-section');
    if (ocrSection) {
        if (exp.ocr_data && exp.ocr_data.merchant) {
            ocrSection.classList.remove('hidden');
            const merchantEl = document.getElementById('ocr-merchant');
            if (merchantEl) merchantEl.textContent = exp.ocr_data.merchant;
            const ocrDateEl = document.getElementById('ocr-date');
            if (ocrDateEl) ocrDateEl.textContent = `Receipt Date: ${exp.ocr_data.date || 'N/A'}`;
            const ocrDescEl = document.getElementById('ocr-desc');
            if (ocrDescEl) ocrDescEl.textContent = exp.ocr_data.description || 'Receipt items verified successfully.';
        } else {
            ocrSection.classList.add('hidden');
        }
    }

    // Policy Compliance (RAG)
    const policyBadge = document.getElementById('policy-status-badge');
    const violationsBox = document.getElementById('violations-box');
    const violationsList = document.getElementById('violations-list');
    const policyText = document.getElementById('policy-text');
    
    if (violationsList) violationsList.innerHTML = '';
    
    if (exp.policy_report) {
        if (policyText) policyText.textContent = exp.policy_report.policy_text || 'No policy context matched.';
        
        if (exp.policy_report.compliant) {
            if (policyBadge) {
                policyBadge.className = 'badge badge-success';
                policyBadge.innerHTML = '<i class="fa-solid fa-circle-check"></i> Compliant';
            }
            if (violationsBox) violationsBox.classList.add('hidden');
        } else {
            if (policyBadge) {
                policyBadge.className = 'badge badge-danger';
                policyBadge.innerHTML = '<i class="fa-solid fa-circle-xmark"></i> Policy Violations';
            }
            if (violationsBox) violationsBox.classList.remove('hidden');
            
            const violations = exp.policy_report.violations || [];
            if (violationsList) {
                violations.forEach(v => {
                    const li = document.createElement('li');
                    li.textContent = v;
                    violationsList.appendChild(li);
                });
            }
        }
    } else {
        if (policyBadge) {
            policyBadge.className = 'badge badge-warning';
            policyBadge.innerHTML = '<i class="fa-solid fa-circle-info"></i> Unchecked';
        }
        if (violationsBox) violationsBox.classList.add('hidden');
        if (policyText) policyText.textContent = 'Corporate policy rules not matched.';
    }

    // Fraud Evaluation
    const riskFill = document.getElementById('risk-score-fill');
    const riskScoreVal = document.getElementById('risk-score-value');
    const riskLevelLabel = document.getElementById('risk-level-label');
    const flagList = document.getElementById('flag-list');
    const dupBox = document.getElementById('duplicate-details-box');
    
    if (flagList) flagList.innerHTML = '';
    if (dupBox) dupBox.classList.add('hidden');
    
    if (exp.fraud_report) {
        const score = exp.fraud_report.risk_score || 0;
        const level = exp.fraud_report.risk_level || 'low';
        
        if (riskScoreVal) riskScoreVal.textContent = score;
        if (riskFill) {
            riskFill.style.width = `${score}%`;
            riskFill.className = `risk-gauge-fill ${level}`;
        }
        
        if (riskLevelLabel) {
            riskLevelLabel.textContent = level;
            riskLevelLabel.className = `badge badge-${level === 'high' ? 'danger' : level === 'medium' ? 'warning' : 'success'}`;
        }
        
        // Render Flag Badges
        const flags = exp.fraud_report.flags || [];
        const allFlags = ["DUPLICATE_CLAIM", "ROUND_AMOUNT", "WEEKEND_SUBMISSION", "MONTHLY_LIMIT_EXCEEDED"];
        
        if (flagList) {
            allFlags.forEach(f => {
                const span = document.createElement('span');
                span.className = `flag-item ${flags.includes(f) ? 'active' : ''}`;
                span.textContent = f.replace(/_/g, ' ');
                flagList.appendChild(span);
            });
        }
        
        // Duplicate Alert Details
        if (flags.includes('DUPLICATE_CLAIM') && exp.fraud_report.duplicate_details) {
            if (dupBox) dupBox.classList.remove('hidden');
            const dup = exp.fraud_report.duplicate_details;
            
            const dupSessionEl = document.getElementById('dup-session-id');
            if (dupSessionEl) dupSessionEl.textContent = dup.session_id.substring(0, 10) + '...';
            
            const dupAmountEl = document.getElementById('dup-amount');
            if (dupAmountEl) dupAmountEl.textContent = `$${parseFloat(dup.amount).toFixed(2)}`;
            
            const dupDateEl = document.getElementById('dup-date');
            if (dupDateEl) dupDateEl.textContent = dup.date;
            
            const dupBadge = document.getElementById('dup-status');
            if (dupBadge) {
                dupBadge.textContent = dup.status;
                dupBadge.className = `badge status-${dup.status}`;
            }
        }
    } else {
        if (riskScoreVal) riskScoreVal.textContent = '0';
        if (riskFill) {
            riskFill.style.width = '0%';
            riskFill.className = 'risk-gauge-fill low';
        }
        if (riskLevelLabel) {
            riskLevelLabel.textContent = 'Unchecked';
            riskLevelLabel.className = 'badge badge-warning';
        }
    }

    // Toggle Action Footer
    const actionPanel = document.getElementById('action-panel');
    const decisionBox = document.getElementById('decision-status-box');
    const decisionVal = document.getElementById('decision-status-value');
    
    if (exp.status === 'pending') {
        if (actionPanel) actionPanel.classList.remove('hidden');
        if (decisionBox) decisionBox.classList.add('hidden');
    } else {
        if (actionPanel) actionPanel.classList.add('hidden');
        if (decisionBox) {
            decisionBox.classList.remove('hidden');
            decisionBox.className = `decision-status status-${exp.status}`;
        }
        if (decisionVal) decisionVal.textContent = exp.status.toUpperCase();
    }
}

async function handleAction(decision) {
    if (!selectedExpense) return;
    
    const actionPanel = document.getElementById('action-panel');
    if (actionPanel) {
        actionPanel.innerHTML = `<div class="loading-spinner"><i class="fa-solid fa-circle-notch fa-spin"></i> Resuming HisabAI Workflow...</div>`;
    }
    
    try {
        const response = await fetch(`/api/expenses/${selectedExpense.session_id}/action`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ decision })
        });
        
        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Failed to submit decision');
        }
        
        // Refresh local view
        await fetchExpenses();
        await fetchEmailLogs();
        
    } catch (error) {
        alert('Action Error: ' + error.message);
        console.error('Error during action resumption:', error);
        
        // Restore buttons
        if (actionPanel) {
            actionPanel.innerHTML = `
                <button class="btn btn-danger" id="btn-reject"><i class="fa-solid fa-ban"></i> Reject Claim</button>
                <button class="btn btn-success" id="btn-approve"><i class="fa-solid fa-check-double"></i> Approve Claim</button>
            `;
            const approveEl = document.getElementById('btn-approve');
            if (approveEl) approveEl.addEventListener('click', () => handleAction('approve'));
            const rejectEl = document.getElementById('btn-reject');
            if (rejectEl) rejectEl.addEventListener('click', () => handleAction('reject'));
        }
    }
}
