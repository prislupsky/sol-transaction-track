// Global state
let currentPage = 1;
let currentPageSize = 10;
let currentFilters = {
    search: '',
    indicator: '',
    balance_min: null,
    balance_max: null,
    transaction_type: '',
    date_from: '',
    date_to: ''
};
let refreshInterval;
let selectedRecord = null;

// DOM elements
const addressInput = document.getElementById('addressInput');
const motherAddressInput = document.getElementById('motherAddressInput');
const insertBtn = document.getElementById('insertBtn');
const insertSpinner = document.getElementById('insertSpinner');
const testBtn = document.getElementById('testBtn');
const searchInput = document.getElementById('searchInput');
const searchBtn = document.getElementById('searchBtn');
const dataTableBody = document.getElementById('dataTableBody');
const pagination = document.getElementById('pagination');
const pageSizeSelect = document.getElementById('pageSizeSelect');
const loadingOverlay = document.getElementById('loadingOverlay');
const notification = document.getElementById('notification');
const notificationMessage = document.getElementById('notificationMessage');
const notificationClose = document.getElementById('notificationClose');

// Initialize app
document.addEventListener('DOMContentLoaded', function() {
    setupEventListeners();
    loadData();
    startAutoRefresh();
});

// Event listeners
function setupEventListeners() {
    // Insert button
    insertBtn.addEventListener('click', handleInsert);
    
    // Test button
    testBtn.addEventListener('click', handleTestAddress);
    
    // Toggle switch
    setupToggleSwitch();
    
    // Search
    searchBtn.addEventListener('click', handleSearch);
    searchInput.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            handleSearch();
        }
    });
    
    // Page size change
    pageSizeSelect.addEventListener('change', function() {
        currentPageSize = parseInt(this.value);
        currentPage = 1;
        loadData();
    });
    
    // Filter dropdowns - use click instead of hover
    setupDropdowns();
    
    // Notification close
    notificationClose.addEventListener('click', hideNotification);
    
    // No external action buttons anymore
    
    // Auto-hide notification after 5 seconds
    setTimeout(hideNotification, 5000);
}

// Handle insert
async function handleInsert() {
    const address = addressInput.value.trim();
    const motherAddress = motherAddressInput.value.trim();
    const indicator = document.querySelector('input[name="indicator"]:checked')?.value;
    
    if (!address || !indicator) {
        showNotification('Please fill in address and select an indicator', 'error');
        return;
    }
    
    // Basic Solana address validation
    if (!isValidSolanaAddress(address)) {
        showNotification('Please enter a valid Solana address (32-44 characters, base58 encoded)', 'error');
        return;
    }
    
    // Validate mother address only if provided
    if (motherAddress && !isValidSolanaAddress(motherAddress)) {
        showNotification('Please enter a valid mother address (32-44 characters, base58 encoded)', 'error');
        return;
    }
    
    // Show loading state
    insertBtn.disabled = true;
    insertSpinner.classList.add('active');
    
    try {
        // Use direct API endpoint for immediate processing
        const response = await fetch('/api/address', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                address: address,
                mother_address: motherAddress || null,
                indicator: indicator.toLowerCase()
            })
        });
        
        if (response.ok) {
            const result = await response.json();
            
            if (result.status === 'completed' && result.data) {
                const data = result.data;
                const txInfo = data.last_transaction;
                
                if (txInfo && txInfo.amount > 0) {
                    const direction = txInfo.is_sent ? 'Sent' : 'Received';
                    showNotification(`✅ ${result.message}! Last transaction: ${direction} ${txInfo.amount.toFixed(6)} SOL`, 'success');
                } else {
                    showNotification(`✅ ${result.message}! ${data.last_active_time}`, 'success');
                }
            } else {
                showNotification('Address processed successfully!', 'success');
            }
            
            // Clear form and reset toggle
            addressInput.value = '';
            motherAddressInput.value = '';
            resetToggleToDefault();
            
            // Force a data refresh after a short delay
            setTimeout(() => {
                loadData();
            }, 2000);
        } else {
            const error = await response.json();
            showNotification(`Error: ${error.detail}`, 'error');
        }
    } catch (error) {
        showNotification(`Network error: ${error.message}`, 'error');
    } finally {
        insertBtn.disabled = false;
        insertSpinner.classList.remove('active');
    }
}

// Validate Solana address format
function isValidSolanaAddress(address) {
    // Basic validation: check length and characters
    if (!address || address.length < 32 || address.length > 44) {
        return false;
    }
    
    // Check if it contains only base58 characters
    const base58Regex = /^[1-9A-HJ-NP-Za-km-z]+$/;
    return base58Regex.test(address);
}

// Handle search
function handleSearch() {
    currentFilters.search = searchInput.value.trim();
    currentPage = 1;
    loadData();
}

// Handle filter clicks
function handleFilterClick(e) {
    e.preventDefault();
    const filterType = e.target.getAttribute('data-filter');
    const filterValue = e.target.getAttribute('data-value');
    
    switch (filterType) {
        case 'time':
            handleTimeFilter(filterValue);
            break;
        case 'indicator':
            currentFilters.indicator = filterValue === 'all' ? '' : filterValue;
            break;
        case 'balance':
            handleBalanceFilter(filterValue);
            break;
        case 'transaction':
            currentFilters.transaction_type = filterValue === 'all' ? '' : filterValue;
            break;
    }
    
    currentPage = 1;
    loadData();
}

// Handle time filter
function handleTimeFilter(value) {
    const now = new Date();
    let fromDate = '';
    
    switch (value) {
        case 'today':
            fromDate = now.toISOString().split('T')[0];
            break;
        case 'week':
            const weekAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
            fromDate = weekAgo.toISOString().split('T')[0];
            break;
        case 'month':
            const monthAgo = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
            fromDate = monthAgo.toISOString().split('T')[0];
            break;
        case 'all':
        default:
            fromDate = '';
            break;
    }
    
    currentFilters.date_from = fromDate;
    currentFilters.date_to = '';
}

// Handle balance filter
function handleBalanceFilter(value) {
    switch (value) {
        case '0-1':
            currentFilters.balance_min = 0;
            currentFilters.balance_max = 1;
            break;
        case '1-10':
            currentFilters.balance_min = 1;
            currentFilters.balance_max = 10;
            break;
        case '10+':
            currentFilters.balance_min = 10;
            currentFilters.balance_max = null;
            break;
        case 'all':
        default:
            currentFilters.balance_min = null;
            currentFilters.balance_max = null;
            break;
    }
}

// Load data from API
async function loadData() {
    try {
        // Build query parameters
        const params = new URLSearchParams({
            page: currentPage,
            page_size: currentPageSize
        });
        
        // Add filters
        Object.keys(currentFilters).forEach(key => {
            if (currentFilters[key] !== '' && currentFilters[key] !== null) {
                params.append(key, currentFilters[key]);
            }
        });
        
        const response = await fetch(`/api/addresses?${params}`);
        
        if (response.ok) {
            const data = await response.json();
            renderTable(data.data);
            renderPagination(data);
        } else {
            console.error('Failed to load data');
            showNotification('Failed to load data', 'error');
        }
    } catch (error) {
        console.error('Error loading data:', error);
        showNotification(`Error loading data: ${error.message}`, 'error');
    }
}

// Render table
function renderTable(data) {
    dataTableBody.innerHTML = '';
    
    if (data.length === 0) {
        dataTableBody.innerHTML = `
            <tr>
                <td colspan="6" style="text-align: center; color: #666; padding: 40px;">
                    No records found
                </td>
            </tr>
        `;
        return;
    }
    
    data.forEach(record => {
        const row = document.createElement('tr');
        
        // Parse transaction data
        let transactionInfo = 'No transaction data';
        try {
            const txData = JSON.parse(record.last_transaction);
            const direction = txData.is_sent ? 'Sent' : 'Received';
            const directionClass = txData.is_sent ? 'sent' : 'received';
            transactionInfo = `
                <div class="transaction-info">
                    <span class="${directionClass}">${direction}</span>
                    <span class="amount">${txData.amount.toFixed(4)} SOL</span>
                    <div style="font-size: 10px; color: #999; margin-top: 2px;">
                        ${txData.counterpart_address.length > 20 ? 
                            txData.counterpart_address.substring(0, 20) + '...' : 
                            txData.counterpart_address}
                    </div>
                </div>
            `;
        } catch (e) {
            transactionInfo = record.last_transaction;
        }
        
        row.innerHTML = `
                <td>
                    <div class="address-display" title="Click to copy: ${record.address}" onclick="copyToClipboard('${record.address}', 'address')">
                        ${record.address}
                    </div>
                </td>
            <td>${record.last_active_time}</td>
            <td>
                <span class="indicator-badge ${record.indicator.toLowerCase()}">
                    ${record.indicator}
                </span>
            </td>
            <td>
                <span class="balance-display">
                    ${record.current_money.toFixed(4)} SOL
                </span>
            </td>
            <td>${transactionInfo}</td>
                <td>
                    <div class="address-display" title="Click to copy: ${record.mother_address}" onclick="copyToClipboard('${record.mother_address}', 'mother address')">
                        ${record.mother_address}
                    </div>
                </td>
            <td>
                <div class="inline-action-buttons">
                    <button class="inline-action-btn inline-solscan-btn" onclick="openSolscan('${record.address}')" title="Open in SolScan">
                        <span>🔍</span> SolScan
                    </button>
                    <button class="inline-action-btn inline-gmgn-btn" onclick="openGmgn('${record.address}')" title="Open in GmGn">
                        <span>📊</span> GmGn
                    </button>
                    <button class="inline-action-btn inline-delete-btn" onclick="deleteRecord(${record.id})" title="Delete Record">
                        <span>🗑️</span> Delete
                    </button>
                </div>
            </td>
        `;
        
        dataTableBody.appendChild(row);
    });
}

// Render pagination
function renderPagination(data) {
    pagination.innerHTML = '';
    
    if (data.total_pages <= 1) return;
    
    // Previous button
    const prevBtn = document.createElement('button');
    prevBtn.textContent = '‹ Previous';
    prevBtn.disabled = data.page === 1;
    prevBtn.onclick = () => changePage(data.page - 1);
    pagination.appendChild(prevBtn);
    
    // Page numbers
    const startPage = Math.max(1, data.page - 2);
    const endPage = Math.min(data.total_pages, data.page + 2);
    
    if (startPage > 1) {
        const firstBtn = document.createElement('button');
        firstBtn.textContent = '1';
        firstBtn.onclick = () => changePage(1);
        pagination.appendChild(firstBtn);
        
        if (startPage > 2) {
            const ellipsis = document.createElement('span');
            ellipsis.textContent = '...';
            ellipsis.style.padding = '6px 12px';
            pagination.appendChild(ellipsis);
        }
    }
    
    for (let i = startPage; i <= endPage; i++) {
        const pageBtn = document.createElement('button');
        pageBtn.textContent = i;
        pageBtn.className = i === data.page ? 'active' : '';
        pageBtn.onclick = () => changePage(i);
        pagination.appendChild(pageBtn);
    }
    
    if (endPage < data.total_pages) {
        if (endPage < data.total_pages - 1) {
            const ellipsis = document.createElement('span');
            ellipsis.textContent = '...';
            ellipsis.style.padding = '6px 12px';
            pagination.appendChild(ellipsis);
        }
        
        const lastBtn = document.createElement('button');
        lastBtn.textContent = data.total_pages;
        lastBtn.onclick = () => changePage(data.total_pages);
        pagination.appendChild(lastBtn);
    }
    
    // Next button
    const nextBtn = document.createElement('button');
    nextBtn.textContent = 'Next ›';
    nextBtn.disabled = data.page === data.total_pages;
    nextBtn.onclick = () => changePage(data.page + 1);
    pagination.appendChild(nextBtn);
}

// Change page
function changePage(page) {
    currentPage = page;
    loadData();
}

// Delete record
async function deleteRecord(id) {
    if (!confirm('Are you sure you want to delete this record?')) {
        return;
    }
    
    try {
        const response = await fetch(`/api/addresses/${id}/status`, {
            method: 'PUT'
        });
        
        if (response.ok) {
            showNotification('Record deleted successfully', 'success');
            loadData(); // Reload data to reflect changes
        } else {
            const error = await response.json();
            showNotification(`Error: ${error.detail}`, 'error');
        }
    } catch (error) {
        showNotification(`Network error: ${error.message}`, 'error');
    }
}

// Show notification
function showNotification(message, type = 'success') {
    notificationMessage.textContent = message;
    notification.className = `notification active ${type}`;
    
    // Auto-hide after 5 seconds
    setTimeout(hideNotification, 5000);
}

// Hide notification
function hideNotification() {
    notification.classList.remove('active');
}

// Start auto-refresh
function startAutoRefresh() {
    // Clear existing interval if any
    if (refreshInterval) {
        clearInterval(refreshInterval);
    }
    
    // Set up new interval for 5 seconds
    refreshInterval = setInterval(() => {
        loadData();
    }, 5000);
}

// Stop auto-refresh (useful for cleanup)
function stopAutoRefresh() {
    if (refreshInterval) {
        clearInterval(refreshInterval);
        refreshInterval = null;
    }
}

// Handle page visibility change to pause/resume auto-refresh
document.addEventListener('visibilitychange', function() {
    if (document.hidden) {
        stopAutoRefresh();
    } else {
        startAutoRefresh();
    }
});

// Handle test address
async function handleTestAddress() {
    const address = addressInput.value.trim();
    
    if (!address) {
        showNotification('Please enter an address to test', 'error');
        return;
    }
    
    if (!isValidSolanaAddress(address)) {
        showNotification('Please enter a valid Solana address', 'error');
        return;
    }
    
    // Show loading state
    testBtn.disabled = true;
    testBtn.textContent = 'Testing...';
    
    try {
        const response = await fetch(`/api/test-address/${address}`);
        
        if (response.ok) {
            const result = await response.json();
            
            if (result.status === 'success') {
                const txInfo = result.last_transaction;
                const message = `✅ Address Test Results:
                
Balance: ${result.balance.toFixed(4)} SOL
Last Active: ${result.last_active_time}
Last Transaction: ${txInfo.is_sent ? 'Sent' : 'Received'} ${txInfo.amount.toFixed(4)} SOL
Counterpart: ${txInfo.counterpart_address.substring(0, 20)}...`;
                
                showNotification(message, 'success');
            } else {
                showNotification(`❌ Test failed: ${result.error}`, 'error');
            }
        } else {
            showNotification('❌ Test request failed', 'error');
        }
    } catch (error) {
        showNotification(`❌ Network error: ${error.message}`, 'error');
    } finally {
        testBtn.disabled = false;
        testBtn.textContent = 'Test Address';
    }
}

// Inline action button handlers
function openSolscan(address) {
    const url = `https://solscan.io/account/${address}`;
    window.open(url, '_blank');
    showNotification(`Opening SolScan for ${address.substring(0, 20)}...`, 'success');
}

function openGmgn(address) {
    const url = `https://gmgn.ai/sol/address/${address}`;
    window.open(url, '_blank');
    showNotification(`Opening GmGn for ${address.substring(0, 20)}...`, 'success');
}

async function deleteRecord(id) {
    if (!confirm('Are you sure you want to delete this record?')) {
        return;
    }
    
    try {
        const response = await fetch(`/api/addresses/${id}/status`, {
            method: 'PUT'
        });
        
        if (response.ok) {
            showNotification('Record deleted successfully', 'success');
            loadData(); // Reload data to reflect changes
        } else {
            const error = await response.json();
            showNotification(`Error: ${error.detail}`, 'error');
        }
    } catch (error) {
        showNotification(`Network error: ${error.message}`, 'error');
    }
}

// Indicator button setup
function setupToggleSwitch() {
    const indicatorButtons = document.querySelectorAll('.indicator-btn');
    const goodRadio = document.getElementById('good');
    const unsureRadio = document.getElementById('unsure');
    const badRadio = document.getElementById('bad');
    
    // Set default to "Good"
    resetToggleToDefault();
    
    // Add click handlers for indicator buttons
    indicatorButtons.forEach(btn => {
        btn.addEventListener('click', function() {
            const value = this.getAttribute('data-value');
            
            // Remove active class from all buttons
            indicatorButtons.forEach(b => b.classList.remove('active'));
            
            // Add active class to clicked button
            this.classList.add('active');
            
            // Update radio buttons
            goodRadio.checked = false;
            unsureRadio.checked = false;
            badRadio.checked = false;
            
            if (value === 'Good') {
                goodRadio.checked = true;
            } else if (value === 'Unsure') {
                unsureRadio.checked = true;
            } else if (value === 'Bad') {
                badRadio.checked = true;
            }
        });
    });
}

// Reset indicator buttons to default "Good" state
function resetToggleToDefault() {
    const indicatorButtons = document.querySelectorAll('.indicator-btn');
    const goodRadio = document.getElementById('good');
    const unsureRadio = document.getElementById('unsure');
    const badRadio = document.getElementById('bad');
    
    // Reset to "Good" state
    indicatorButtons.forEach(btn => btn.classList.remove('active'));
    document.querySelector('.indicator-btn.good').classList.add('active');
    
    goodRadio.checked = true;
    unsureRadio.checked = false;
    badRadio.checked = false;
}

// Dropdown setup with click behavior
function setupDropdowns() {
    document.querySelectorAll('.dropdown').forEach(dropdown => {
        const btn = dropdown.querySelector('.dropdown-btn');
        const content = dropdown.querySelector('.dropdown-content');
        
        // Toggle dropdown on button click
        btn.addEventListener('click', function(e) {
            e.stopPropagation();
            
            // Close all other dropdowns
            document.querySelectorAll('.dropdown.active').forEach(other => {
                if (other !== dropdown) {
                    other.classList.remove('active');
                }
            });
            
            // Position dropdown relative to button
            if (!dropdown.classList.contains('active')) {
                const rect = btn.getBoundingClientRect();
                content.style.top = (rect.bottom + 5) + 'px';
                content.style.left = (rect.left - 20) + 'px';
            }
            
            // Toggle current dropdown
            dropdown.classList.toggle('active');
        });
        
        // Handle filter selection
        content.querySelectorAll('a').forEach(link => {
            link.addEventListener('click', function(e) {
                e.preventDefault();
                e.stopPropagation();
                
                // Close dropdown
                dropdown.classList.remove('active');
                
                // Handle filter
                handleFilterClick(e);
            });
        });
    });
    
    // Close dropdowns when clicking outside
    document.addEventListener('click', function() {
        document.querySelectorAll('.dropdown.active').forEach(dropdown => {
            dropdown.classList.remove('active');
        });
    });
}

// Copy to clipboard function
async function copyToClipboard(text, type) {
    try {
        await navigator.clipboard.writeText(text);
        showNotification(`${type} copied to clipboard!`, 'success');
    } catch (err) {
        // Fallback for older browsers
        const textArea = document.createElement('textarea');
        textArea.value = text;
        textArea.style.position = 'fixed';
        textArea.style.left = '-999999px';
        textArea.style.top = '-999999px';
        document.body.appendChild(textArea);
        textArea.focus();
        textArea.select();
        
        try {
            document.execCommand('copy');
            showNotification(`${type} copied to clipboard!`, 'success');
        } catch (err) {
            showNotification(`Failed to copy ${type}`, 'error');
        }
        
        document.body.removeChild(textArea);
    }
}

// Global functions for inline buttons
window.openSolscan = openSolscan;
window.openGmgn = openGmgn;
window.deleteRecord = deleteRecord;
window.copyToClipboard = copyToClipboard;
