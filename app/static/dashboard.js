const filter = document.querySelector('#service-filter');
const numberFormat = new Intl.NumberFormat('en-US');
const currencyFormat = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
let trafficChart;
let costChart;
let qualityData;

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}

function currentServiceQuery() {
  return filter.value ? `?service=${encodeURIComponent(filter.value)}` : '';
}

function drawCharts(daily) {
  if (typeof Chart === 'undefined') {
    document.querySelectorAll('.chart-wrap').forEach((box) => { box.textContent = 'Charts need an internet connection to load Chart.js.'; });
    return;
  }
  const labels = daily.map((row) => row.date.slice(8));
  const common = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: 'index', intersect: false },
    plugins: { legend: { labels: { usePointStyle: true, boxWidth: 7, color: '#6e7b90', font: { family: 'DM Sans', size: 11 } } } },
    scales: {
      x: { grid: { display: false }, ticks: { color: '#8a96a9', maxTicksLimit: 10 } },
      y: { beginAtZero: true, grid: { color: '#edf0f5' }, ticks: { color: '#8a96a9' } },
    },
  };
  if (trafficChart) trafficChart.destroy();
  if (costChart) costChart.destroy();
  trafficChart = new Chart(document.querySelector('#traffic-chart'), {
    type: 'line',
    data: { labels, datasets: [
      { label: 'Requests', data: daily.map((row) => row.requests), borderColor: '#5275e8', backgroundColor: '#5275e8', tension: .32, pointRadius: 2, borderWidth: 2, yAxisID: 'y' },
      { label: 'Errors', data: daily.map((row) => row.errors), borderColor: '#e4a83d', backgroundColor: '#e4a83d', tension: .32, pointRadius: 2, borderWidth: 2, yAxisID: 'y1' },
    ] },
    options: { ...common, scales: { ...common.scales, y1: { position: 'right', beginAtZero: true, grid: { drawOnChartArea: false }, ticks: { color: '#8a96a9' } } } },
  });
  costChart = new Chart(document.querySelector('#cost-chart'), {
    type: 'bar',
    data: { labels, datasets: [{ label: 'Cost (USD)', data: daily.map((row) => row.cost_usd), backgroundColor: 'rgba(54, 164, 119, .72)', borderRadius: 4, maxBarThickness: 18 }] },
    options: { ...common, plugins: { ...common.plugins, legend: { display: false } }, scales: { ...common.scales, y: { ...common.scales.y, ticks: { color: '#8a96a9', callback: (value) => `$${value}` } } } },
  });
}

function updateQualityTable() {
  const body = document.querySelector('#quality-rows');
  const selected = filter.value;
  const flagged = qualityData.flagged_records.filter((record) => !selected || record.source.service === selected);
  document.querySelector('#issue-count').textContent = `${flagged.length} flagged record${flagged.length === 1 ? '' : 's'}`;
  document.querySelector('#quality-banner').hidden = flagged.length === 0;
  document.querySelector('#quality-summary').textContent = `${flagged.length} source record${flagged.length === 1 ? '' : 's'} have an issue in this view. Review the details before interpreting totals.`;
  document.querySelector('#quality-heading').textContent = `${flagged.length} data quality item${flagged.length === 1 ? '' : 's'} to review`;
  if (!flagged.length) {
    body.innerHTML = '<tr><td colspan="5" class="empty-state">No flagged records in this view.</td></tr>';
    return;
  }
  body.replaceChildren();
  for (const record of flagged) {
    const row = document.createElement('tr');
    const cells = [
      `#${record.record_id}`,
      record.source.date ?? '—',
      record.source.service ?? '—',
      record.quality_issues.map((issue) => issue.code.replaceAll('_', ' ')).join(', '),
      record.included_in_totals ? 'Included where values are valid' : 'Excluded as duplicate',
    ];
    cells.forEach((value, index) => {
      const cell = document.createElement('td');
      cell.textContent = value;
      if (index === 3) {
        const tag = document.createElement('span');
        tag.className = 'issue-tag';
        tag.textContent = value;
        cell.replaceChildren(tag);
      }
      if (index === 4) cell.className = record.included_in_totals ? 'status-included' : 'status-excluded';
      row.append(cell);
    });
    body.append(row);
  }
}

async function refreshDashboard() {
  const suffix = currentServiceQuery();
  try {
    const summary = await getJson(`/api/summary${suffix}`);
    document.querySelector('#total-requests').textContent = numberFormat.format(summary.total_requests);
    document.querySelector('#total-errors').textContent = numberFormat.format(summary.total_errors);
    document.querySelector('#error-rate').textContent = `${summary.error_rate.toFixed(2)}%`;
    document.querySelector('#total-cost').textContent = currencyFormat.format(summary.total_usage_cost_usd);
    drawCharts(summary.daily);
    updateQualityTable();
  } catch (error) {
    document.querySelector('#quality-summary').textContent = error.message;
    document.querySelector('#quality-heading').textContent = 'Dashboard data could not be loaded';
    document.querySelector('#quality-banner').hidden = false;
  }
}

async function startDashboard() {
  try {
    const [serviceResponse, dataQuality] = await Promise.all([getJson('/api/services'), getJson('/api/quality')]);
    qualityData = dataQuality;
    for (const service of serviceResponse.services) {
      const option = document.createElement('option');
      option.value = service;
      option.textContent = service;
      filter.append(option);
    }
    filter.addEventListener('change', refreshDashboard);
    await refreshDashboard();
  } catch (error) {
    document.querySelector('#quality-heading').textContent = 'Dashboard data could not be loaded';
    document.querySelector('#quality-summary').textContent = error.message;
    document.querySelector('#quality-banner').hidden = false;
  }
}

startDashboard();
