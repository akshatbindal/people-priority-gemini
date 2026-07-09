let map;
let markerLayer;
let currentIssues = [];
let blockDetails = {};

// Initialize map on load
document.addEventListener("DOMContentLoaded", () => {
    initMap();
    loadIssues();
    loadBlocksData();
    setupNormalizingSliders();
});

// Initialize Leaflet Map with a Dark Theme
function initMap() {
    // Centered on Varanasi, India
    map = L.map('map', {
        zoomControl: false,
        attributionControl: false
    }).setView([28.5355, 77.2090], 12);
    
    // Add Zoom Control at top right
    L.control.zoom({ position: 'topright' }).addTo(map);

    // CartoDB Dark Matter tiles
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        maxZoom: 19
    }).addTo(map);

    markerLayer = L.layerGroup().addTo(map);
}

// Setup weights auto-normalization: making sure sliders always sum to 100%
function setupNormalizingSliders() {
    const sliders = [
        document.getElementById('weight-demand'),
        document.getElementById('weight-deprivation'),
        document.getElementById('weight-density'),
        document.getElementById('weight-investment')
    ];

    sliders.forEach(slider => {
        slider.addEventListener('input', function(e) {
            const changedId = e.target.id;
            const changedVal = parseFloat(e.target.value);
            
            // Calculate sum of other sliders
            const others = sliders.filter(s => s.id !== changedId);
            const othersSum = others.reduce((sum, s) => sum + parseFloat(s.value), 0);
            
            const remaining = 100 - changedVal;
            
            if (othersSum === 0) {
                // If all others were 0, distribute equally
                others.forEach(s => s.value = remaining / others.length);
            } else {
                // Distribute proportionally
                others.forEach(s => {
                    const ratio = parseFloat(s.value) / othersSum;
                    s.value = Math.max(0, Math.round(ratio * remaining));
                });
            }
            
            // Force exact 100% adjustment due to rounding errors
            adjustToExact100(sliders, changedId);
            updateSliderLabels();
        });
    });
}

function adjustToExact100(sliders, changedId) {
    let sum = sliders.reduce((s, slider) => s + parseFloat(slider.value), 0);
    let diff = 100 - sum;
    if (diff !== 0) {
        // Adjust the first slider that isn't the one currently dragged
        const adjustTarget = sliders.find(s => s.id !== changedId);
        if (adjustTarget) {
            adjustTarget.value = parseFloat(adjustTarget.value) + diff;
        }
    }
}

function updateSliderLabels() {
    const d = document.getElementById('weight-demand').value;
    const dep = document.getElementById('weight-deprivation').value;
    const den = document.getElementById('weight-density').value;
    const inv = document.getElementById('weight-investment').value;
    
    document.getElementById('val-demand').innerText = `${d}%`;
    document.getElementById('val-deprivation').innerText = `${dep}%`;
    document.getElementById('val-density').innerText = `${den}%`;
    document.getElementById('val-investment').innerText = `${inv}%`;
    
    const sum = parseInt(d) + parseInt(dep) + parseInt(den) + parseInt(inv);
    const sumEl = document.getElementById('weight-total-sum');
    const warningEl = document.getElementById('weight-warning');
    
    sumEl.innerText = sum;
    if (sum !== 100) {
        warningEl.style.display = 'flex';
    } else {
        warningEl.style.display = 'none';
    }
}

function resetWeights() {
    document.getElementById('weight-demand').value = 35;
    document.getElementById('weight-deprivation').value = 35;
    document.getElementById('weight-density').value = 15;
    document.getElementById('weight-investment').value = 15;
    updateSliderLabels();
    applyWeights();
}

// Fetch block details for demographics lookup
async function loadBlocksData() {
    try {
        const response = await fetch("/api/blocks");
        const json = await response.json();
        if (json.status === "success") {
            json.data.forEach(block => {
                blockDetails[block.block_name] = block;
            });
        }
    } catch (e) {
        console.error("Failed to load blocks data:", e);
    }
}

// Fetch and Render Issues
async function loadIssues() {
    const category = document.getElementById("filter-category").value;
    const block = document.getElementById("filter-block").value;
    
    const listContainer = document.getElementById("issues-list-container");
    listContainer.innerHTML = `
        <div class="loading-state">
            <i class="fa-solid fa-spinner fa-spin"></i>
            <p>Loading ranked priority list...</p>
        </div>
    `;

    let url = "/api/issues";
    const params = [];
    if (category) params.push(`category=${category}`);
    if (block) params.push(`block_name=${block}`);
    if (params.length > 0) url += `?${params.join("&")}`;

    try {
        const response = await fetch(url);
        const result = await response.json();
        
        if (result.status === "success") {
            currentIssues = result.data;
            renderIssues(currentIssues);
            plotMapMarkers(currentIssues);
            updateDashboardMetrics(currentIssues);
        } else {
            listContainer.innerHTML = `<div class="empty-state"><i class="fa-solid fa-triangle-exclamation"></i><p>Error fetching data: ${result.detail}</p></div>`;
        }
    } catch (e) {
        listContainer.innerHTML = `<div class="empty-state"><i class="fa-solid fa-triangle-exclamation"></i><p>Failed to connect to backend.</p></div>`;
    }
}

function renderIssues(issues) {
    const listContainer = document.getElementById("issues-list-container");
    document.getElementById("issues-list-count").innerText = `${issues.length} Issues`;
    
    if (issues.length === 0) {
        listContainer.innerHTML = `
            <div class="empty-state">
                <i class="fa-solid fa-folder-open"></i>
                <p>No complaints or issues match the current filters.</p>
            </div>
        `;
        return;
    }

    listContainer.innerHTML = "";
    issues.forEach(issue => {
        const tier = getPriorityTier(issue.priority_score);
        const card = document.createElement("div");
        card.className = "issue-card";
        card.onclick = () => openDrilldown(issue.issue_id);
        
        const catIcons = {
            "roads": "fa-road",
            "water": "fa-droplet",
            "education": "fa-graduation-cap",
            "health": "fa-hospital",
            "sanitation": "fa-trash-can"
        };
        const catLabels = {
            "roads": "Roads & Transport",
            "water": "Water Supply",
            "education": "Education Gap",
            "health": "Public Health",
            "sanitation": "Sanitation"
        };

        const iconClass = catIcons[issue.category.toLowerCase()] || "fa-triangle-exclamation";
        const catLabel = catLabels[issue.category.toLowerCase()] || issue.category;
        
        card.innerHTML = `
            <div class="priority-score-badge ${tier.className}">
                ${issue.priority_score.toFixed(1)}
                <span>Score</span>
            </div>
            <div class="issue-card-content">
                <div class="issue-card-header">
                    <h4 class="issue-title">${issue.representative_title}</h4>
                </div>
                <div class="issue-meta-row">
                    <span class="badge badge-location"><i class="fa-solid fa-location-dot"></i> ${issue.block_name}</span>
                    <span class="badge badge-category"><i class="fa-solid ${iconClass}"></i> ${catLabel}</span>
                    <span class="badge badge-citizen"><i class="fa-solid fa-users"></i> ${issue.citizen_count} citizen reports</span>
                    <span class="badge badge-urgency-${issue.max_urgency.toLowerCase()}">${issue.max_urgency}</span>
                </div>
                <p class="issue-summary">${issue.description_summary}</p>
                
                <div class="ai-justification-block">
                    <div class="just-title-row">
                        <i class="fa-solid fa-brain"></i>
                        <span>Priority Justification</span>
                    </div>
                    <p class="ai-justification-text">"${issue.justification}"</p>
                </div>
                
                <div class="card-action-bar">
                    <button class="inspect-btn">Drill Down & View Evidence <i class="fa-solid fa-arrow-right"></i></button>
                </div>
            </div>
        `;
        listContainer.appendChild(card);
    });
}

function getPriorityTier(score) {
    if (score >= 80) return { label: "Critical", className: "tier-critical", color: "#EF4444" };
    if (score >= 60) return { label: "High", className: "tier-high", color: "#F59E0B" };
    if (score >= 40) return { label: "Medium", className: "tier-medium", color: "#3B82F6" };
    return { label: "Low", className: "tier-low", color: "#10B981" };
}

// Plot Markers on Leaflet Map
function plotMapMarkers(issues) {
    markerLayer.clearLayers();
    
    if (issues.length === 0) return;
    
    let bounds = [];
    issues.forEach(issue => {
        const tier = getPriorityTier(issue.priority_score);
        
        // Custom circle marker
        const marker = L.circleMarker([issue.lat, issue.lng], {
            radius: 8 + Math.min(6, issue.citizen_count / 5), // Size scales with citizen count
            fillColor: tier.color,
            color: "#FFF",
            weight: 1.5,
            opacity: 0.9,
            fillOpacity: 0.8
        });

        // Popup HTML
        const popupContent = `
            <div style="font-family: 'Inter', sans-serif; color: #FFF; background: #0E1326; padding: 4px; border-radius: 8px;">
                <h4 style="margin: 0 0 6px 0; font-size: 13px; font-weight: 700;">${issue.representative_title}</h4>
                <p style="margin: 0 0 4px 0; font-size: 11px; color: #9CA3AF;"><i class="fa-solid fa-location-dot"></i> ${issue.block_name}</p>
                <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 8px;">
                    <span style="font-size: 11px; font-weight: bold; background: ${tier.color}; color: #FFF; padding: 2px 6px; border-radius: 4px;">Score: ${issue.priority_score}</span>
                    <span style="font-size: 11px; color: #E5E7EB;"><i class="fa-solid fa-users"></i> ${issue.citizen_count} Reports</span>
                </div>
            </div>
        `;
        
        marker.bindPopup(popupContent);
        marker.on('click', () => {
            openDrilldown(issue.issue_id);
        });
        markerLayer.addLayer(marker);
        bounds.push([issue.lat, issue.lng]);
    });

    if (bounds.length > 0) {
        map.fitBounds(bounds, { padding: [40, 40] });
    }
}

// Recalculate Dashboard statistics
function updateDashboardMetrics(issues) {
    // 1. Total Grievances
    const totalGrievances = issues.reduce((sum, issue) => sum + issue.citizen_count, 0);
    document.getElementById("metric-grievances").innerText = totalGrievances;
    
    // 2. Deduplicated issues
    document.getElementById("metric-issues").innerText = issues.length;

    // 3. Top Priority Category
    if (issues.length > 0) {
        // Calculate highest average score or frequency
        const categoryCounts = {};
        issues.forEach(i => {
            categoryCounts[i.category] = (categoryCounts[i.category] || 0) + i.citizen_count;
        });
        let topCategory = "N/A";
        let maxCount = -1;
        for (const [cat, count] of Object.entries(categoryCounts)) {
            if (count > maxCount) {
                maxCount = count;
                topCategory = cat.charAt(0).toUpperCase() + cat.slice(1);
            }
        }
        document.getElementById("metric-top-sector").innerText = topCategory;
    } else {
        document.getElementById("metric-top-sector").innerText = "N/A";
    }

    // 4. Historical MPLADS Projects
    document.getElementById("metric-utilization").innerText = "16 Projects";
}

// POST Recalculation weights
async function applyWeights() {
    const d = parseFloat(document.getElementById('weight-demand').value);
    const dep = parseFloat(document.getElementById('weight-deprivation').value);
    const den = parseFloat(document.getElementById('weight-density').value);
    const inv = parseFloat(document.getElementById('weight-investment').value);

    const listContainer = document.getElementById("issues-list-container");
    listContainer.innerHTML = `
        <div class="loading-state">
            <i class="fa-solid fa-arrows-spin fa-spin"></i>
            <p>Re-calculating scores dynamically...</p>
        </div>
    `;

    try {
        const response = await fetch("/api/recalculate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                weight_demand: d,
                weight_deprivation: dep,
                weight_density: den,
                weight_investment: inv
            })
        });
        const result = await response.json();
        if (result.status === "success") {
            currentIssues = result.data;
            renderIssues(currentIssues);
            plotMapMarkers(currentIssues);
            updateDashboardMetrics(currentIssues);
        } else {
            alert("Error running recalculation: " + result.detail);
        }
    } catch (e) {
        alert("Failed to submit recalculation query.");
    }
}

// Drilldown Modal Controller
async function openDrilldown(issueId) {
    const issue = currentIssues.find(i => i.issue_id === issueId);
    if (!issue) return;
    
    // Set headers
    const catLabels = {
        "roads": "Roads & Transport",
        "water": "Water Supply",
        "education": "Education Gap",
        "health": "Public Health",
        "sanitation": "Sanitation"
    };
    document.getElementById("modal-category").innerText = catLabels[issue.category.toLowerCase()] || issue.category;
    document.getElementById("modal-title").innerText = issue.representative_title;
    document.getElementById("modal-location").innerHTML = `<i class="fa-solid fa-location-dot"></i> Block: ${issue.block_name}`;
    document.getElementById("modal-score").innerText = issue.priority_score.toFixed(1);
    document.getElementById("modal-justification").innerText = issue.justification;

    // Load demographics context
    const blockDemo = blockDetails[issue.block_name];
    if (blockDemo) {
        document.getElementById("modal-stat-pop").innerText = blockDemo.population.toLocaleString();
        document.getElementById("modal-stat-density").innerText = `${blockDemo.density.toLocaleString()} / km²`;
        
        const depKey = `deprivation_${issue.category.toLowerCase()}`;
        const depVal = blockDemo[depKey] || 0.50;
        document.getElementById("modal-stat-deprivation").innerText = depVal.toFixed(2);
    } else {
        document.getElementById("modal-stat-pop").innerText = "Unknown";
        document.getElementById("modal-stat-density").innerText = "Unknown";
        document.getElementById("modal-stat-deprivation").innerText = "0.50";
    }

    // Set Loading evidence
    const timeline = document.getElementById("modal-evidence-container");
    timeline.innerHTML = `<div class="loading-state"><i class="fa-solid fa-circle-notch fa-spin"></i><p>Loading grievances...</p></div>`;

    document.getElementById("drilldown-modal").classList.add("active");

    try {
        const response = await fetch(`/api/issues/${issueId}/submissions`);
        const result = await response.json();
        
        if (result.status === "success") {
            const subs = result.data;
            document.getElementById("modal-evidence-count").innerText = subs.length;
            renderEvidence(subs);
        } else {
            timeline.innerHTML = `<p>Error loading evidence details.</p>`;
        }
    } catch (e) {
        timeline.innerHTML = `<p>Failed to connect to API.</p>`;
    }
}

function renderEvidence(submissions) {
    const timeline = document.getElementById("modal-evidence-container");
    
    if (submissions.length === 0) {
        timeline.innerHTML = `<p>No raw complaints linked to this issue cluster.</p>`;
        return;
    }

    timeline.innerHTML = "";
    submissions.forEach(sub => {
        const dateStr = new Date(sub.timestamp).toLocaleString("en-IN", {
            day: "numeric",
            month: "short",
            hour: "2-digit",
            minute: "2-digit"
        });
        
        const card = document.createElement("div");
        card.className = "evidence-card";
        
        let attachmentBadge = "";
        if (sub.message_type === "voice") {
            attachmentBadge = `<span class="attachment-badge"><i class="fa-solid fa-microphone"></i> Voice Note</span>`;
        } else if (sub.message_type === "photo") {
            attachmentBadge = `<span class="attachment-badge"><i class="fa-solid fa-image"></i> Photo Attachment</span>`;
        } else if (sub.message_type === "video") {
            attachmentBadge = `<span class="attachment-badge"><i class="fa-solid fa-video"></i> Video Clip</span>`;
        }
        
        let subTextHTML = "";
        // Show translation if language was not English
        if (sub.detected_language && sub.detected_language.toLowerCase() !== "english") {
            subTextHTML = `
                <div class="evidence-text-original" title="Original text in ${sub.detected_language}">${sub.original_text}</div>
                <div class="evidence-text-translated"><i class="fa-solid fa-language" style="color:#8b5cf6;" title="AI English Translation"></i> ${sub.translated_text}</div>
            `;
        } else {
            subTextHTML = `<div class="evidence-text-translated">${sub.original_text}</div>`;
        }

        card.innerHTML = `
            <div class="evidence-header">
                <span class="evidence-id">ID: ${sub.submission_id}</span>
                <span class="evidence-date">${dateStr}</span>
            </div>
            
            ${subTextHTML}
            
            <div class="evidence-footer">
                <span class="lang-tag">${sub.detected_language || 'en'}</span>
                <div class="evidence-badges">
                    ${attachmentBadge}
                    <span class="badge ${sub.urgency === 'Critical' ? 'badge-urgency-critical' : sub.urgency === 'High' ? 'badge-urgency-high' : sub.urgency === 'Medium' ? 'badge-urgency-medium' : 'badge-urgency-low'}">${sub.urgency}</span>
                </div>
            </div>
        `;
        
        timeline.appendChild(card);
    });
}

function closeModal() {
    document.getElementById("drilldown-modal").classList.remove("active");
}

// Reset Demo Data
async function resetDemoData() {
    if (!confirm("Are you sure you want to delete all dynamic complaints and reset the dashboard?")) return;
    
    try {
        const response = await fetch("/api/reset", { method: "POST" });
        const result = await response.json();
        if (result.status === "success") {
            alert(result.message);
            window.location.reload();
        } else {
            alert("Reset failed: " + result.detail);
        }
    } catch (e) {
        alert("Failed to send reset instruction.");
    }
}
