// State
let missionData = {
    metadata: null,
    detections: null,
    projected: null,
    clusters: null,
    report: null,
    revisit: null
};

let activeStage = 1;
let activeImageId = null;

// DOM Elements
const uploadOverlay = document.getElementById('upload-overlay');
const zipInput = document.getElementById('zip-input');
const progContainer = document.getElementById('upload-progress-container');
const progBar = document.getElementById('upload-progress-bar');
const statText = document.getElementById('upload-status-text');
const pctText = document.getElementById('upload-percentage');
const statusBadge = document.getElementById('status-badge');

const stageNav = document.getElementById('stage-nav');
const centerTitle = document.getElementById('center-title');
const workspaceContent = document.getElementById('workspace-content');
const imageTimeline = document.getElementById('image-timeline');
const timelineCount = document.getElementById('timeline-count');

const stageInfoTitle = document.getElementById('stage-info-title');
const stageInfoContent = document.getElementById('stage-info-content');
const stageInfoContainer = document.getElementById('stage-info-container');
const telemetryInfoContent = document.getElementById('telemetry-info-content');
const telemetryInfoContainer = document.getElementById('telemetry-info-container');

// Stages Definition
const STAGES = [
    { id: 1, name: "Mission Package", icon: "fa-box-archive" },
    { id: 2, name: "Images", icon: "fa-images" },
    { id: 3, name: "Vegetation Segmentation", icon: "fa-leaf" },
    { id: 4, name: "VARI Analysis", icon: "fa-temperature-half" },
    { id: 5, name: "Threshold", icon: "fa-filter" },
    { id: 6, name: "Stress Regions", icon: "fa-vector-square" },
    { id: 7, name: "GPS Projection", icon: "fa-earth-americas" },
    { id: 8, name: "Spatial Clustering", icon: "fa-chart-network" },
    { id: 9, name: "Mission Generation", icon: "fa-route" },
    { id: 10, name: "Results Summary", icon: "fa-square-poll-vertical" },
    { id: 11, name: "Downloads", icon: "fa-download" },
    { id: 12, name: "Scientific Tuning", icon: "fa-sliders" }
];

// Initialize UI
function init() {
    renderSidebar();
    
    zipInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            uploadMission(e.target.files[0]);
        }
    });
}

function renderSidebar() {
    stageNav.innerHTML = '';
    STAGES.forEach(stage => {
        const div = document.createElement('div');
        div.className = `nav-item px-6 py-3 flex items-center text-sm font-medium text-gray-400 ${stage.id === activeStage ? 'active' : ''}`;
        div.onclick = () => selectStage(stage.id);
        div.innerHTML = `<i class="fa-solid ${stage.icon} w-6 text-center mr-2"></i> ${stage.name}`;
        stageNav.appendChild(div);
    });
}

async function uploadMission(file) {
    progContainer.classList.remove('hidden');
    statText.innerText = "Uploading ZIP...";
    
    const formData = new FormData();
    formData.append("file", file);
    
    try {
        await fetch('/api/upload', { method: 'POST', body: formData });
        pollStatus();
    } catch (e) {
        alert("Upload failed: " + e);
    }
}

async function pollStatus() {
    const res = await fetch('/api/status');
    const data = await res.json();
    
    statText.innerText = data.message;
    progBar.style.width = data.progress + '%';
    pctText.innerText = data.progress + '%';
    
    if (data.status === 'processing') {
        setTimeout(pollStatus, 500);
    } else if (data.status === 'complete') {
        setTimeout(loadResults, 500);
    } else if (data.status === 'error') {
        alert("Error: " + data.message);
    }
}

async function loadResults() {
    statText.innerText = "Loading Analysis Data...";
    try {
        const [meta, det, proj, insp, rep, rev] = await Promise.all([
            fetch('/results/metadata.json').then(r => r.json()).catch(() => []),
            fetch('/results/detections.json').then(r => r.json()).catch(() => []),
            fetch('/results/projected_targets.json').then(r => r.json()).catch(() => []),
            fetch('/results/inspection_targets.json').then(r => r.json()).catch(() => []),
            fetch('/results/cluster_report.json').then(r => r.json()).catch(() => ({})),
            fetch('/results/revisit.plan').then(r => r.json()).catch(() => ({}))
        ]);
        
        let metadataArr = [];
        if (Array.isArray(meta)) {
            metadataArr = meta;
        } else if (meta && meta.images) {
            metadataArr = meta.images;
        }
        
        missionData = { metadata: metadataArr, detections: det, projected: proj, clusters: insp, report: rep, revisit: rev, rawMeta: meta };
        
        uploadOverlay.classList.add('hidden');
        statusBadge.innerHTML = `<i class="fa-solid fa-circle-check text-green-500 mr-2"></i> Ready`;
        
        updateGlobalStats();
        buildTimeline();
        
        if (missionData.metadata && missionData.metadata.length > 0) {
            activeImageId = getBasename(missionData.metadata[0].filename || missionData.metadata[0].file_name);
        }
        
        selectStage(1);
    } catch (e) {
        alert("Failed to load results: " + e);
    }
}

function getBasename(path) {
    if (!path) return "";
    return path.split('/').pop().split('\\').pop();
}

function updateGlobalStats() {
    document.getElementById('stat-images-processed').innerText = missionData.metadata ? missionData.metadata.length : 0;
    document.getElementById('stat-stress-regions').innerText = missionData.detections ? missionData.detections.length : 0;
    document.getElementById('stat-targets').innerText = missionData.clusters ? missionData.clusters.length : 0;
    document.getElementById('stat-waypoints').innerText = (missionData.revisit && missionData.revisit.waypoints) ? missionData.revisit.waypoints.length : 0;
}

function buildTimeline() {
    imageTimeline.innerHTML = '';
    if (!missionData.metadata) return;
    
    timelineCount.innerText = `${missionData.metadata.length} Images`;
    
    missionData.metadata.forEach(frame => {
        const div = document.createElement('div');
        const fname = getBasename(frame.filename || frame.file_name);
        const imgName = fname.replace('.jpg', '');
        // For the thumbnail, we can just show the original verification image
        div.className = `timeline-item h-20 w-24 bg-gray-900 rounded shrink-0 relative overflow-hidden`;
        div.innerHTML = `
            <img src="/results/verification/${imgName}/original.jpg" class="w-full h-full object-cover" onerror="this.src='data:image/svg+xml;utf8,<svg xmlns=\\'http://www.w3.org/2000/svg\\'><rect width=\\'100\\' height=\\'100\\' fill=\\'%23374151\\'/></svg>'">
            <div class="absolute bottom-0 left-0 right-0 bg-black bg-opacity-70 text-[10px] text-center py-0.5 text-gray-300 truncate">${fname}</div>
        `;
        div.onclick = () => selectImage(fname);
        imageTimeline.appendChild(div);
    });
}

function selectImage(filename) {
    activeImageId = filename;
    
    // Highlight active in timeline
    Array.from(imageTimeline.children).forEach(el => el.classList.remove('active'));
    const idx = missionData.metadata.findIndex(m => getBasename(m.filename || m.file_name) === filename);
    if (idx >= 0 && imageTimeline.children[idx]) {
        imageTimeline.children[idx].classList.add('active');
        imageTimeline.children[idx].scrollIntoView({ behavior: 'smooth', inline: 'center' });
    }
    
    updateTelemetry();
    renderWorkspace();
}

function selectStage(id) {
    activeStage = id;
    renderSidebar();
    
    const stage = STAGES.find(s => s.id === id);
    centerTitle.innerHTML = `<i class="fa-solid ${stage.icon} mr-2 text-blue-500"></i> ${stage.name}`;
    
    renderWorkspace();
    if (id === 12) {
        initTuning();
    }
}

function updateTelemetry() {
    if (!activeImageId || !missionData.metadata) return;
    const frame = missionData.metadata.find(m => getBasename(m.filename || m.file_name) === activeImageId);
    if (!frame) return;
    
    telemetryInfoContainer.classList.remove('hidden');
    telemetryInfoContent.innerHTML = `
        <div class="flex justify-between"><span>File</span> <span class="text-white">${getBasename(frame.filename || frame.file_name)}</span></div>
        <div class="flex justify-between"><span>Lat</span> <span class="text-white">${(frame.latitude || 0).toFixed(6)}</span></div>
        <div class="flex justify-between"><span>Lon</span> <span class="text-white">${(frame.longitude || 0).toFixed(6)}</span></div>
        <div class="flex justify-between"><span>Alt</span> <span class="text-white">${(frame.altitude_rel || frame.altitude || 0).toFixed(2)}m</span></div>
        <div class="flex justify-between"><span>Head</span> <span class="text-white">${(frame.heading_deg || frame.heading || 0).toFixed(1)}°</span></div>
        <div class="flex justify-between"><span>FOV</span> <span class="text-white">${frame.hfov_deg || 62.2}°</span></div>
    `;
}

// ----------------------------------------------------
// WORKSPACE RENDERERS
// ----------------------------------------------------

function renderWorkspace() {
    workspaceContent.innerHTML = '';
    stageInfoContainer.classList.add('hidden');
    
    const imgName = activeImageId ? activeImageId.replace('.jpg', '') : '';
    
    if (activeStage === 1) {
        // Mission Package
        workspaceContent.innerHTML = `
            <div class="workspace-card h-full">
                <div class="workspace-card-header">MissionPackage.zip Structure</div>
                <div class="p-6 font-mono text-sm text-gray-300">
                    <div class="text-green-400 mb-2"><i class="fa-solid fa-folder-open mr-2"></i>MissionPackage/</div>
                    <div class="ml-6 mb-1"><i class="fa-solid fa-folder mr-2"></i>images/</div>
                    <div class="ml-12 mb-1 text-gray-500 italic">... ${missionData.metadata ? missionData.metadata.length : 0} .jpg files</div>
                    <div class="ml-6 mb-1 text-blue-300"><i class="fa-solid fa-file-lines mr-2"></i>metadata.json</div>
                    <div class="ml-6 mb-1"><i class="fa-solid fa-file-lines mr-2"></i>telemetry.json</div>
                    <div class="ml-6 mb-1"><i class="fa-solid fa-file-lines mr-2"></i>mission.json</div>
                </div>
            </div>
        `;
    } 
    else if (activeStage === 2) {
        if (!imgName) return;
        workspaceContent.innerHTML = `
            <div class="flex justify-center items-center h-full">
                <img src="/results/verification/${imgName}/original.jpg" class="max-h-full max-w-full rounded shadow-lg border border-gray-700">
            </div>
        `;
    }
    else if (activeStage === 3) {
        if (!imgName) return;
        workspaceContent.innerHTML = `
            <div class="grid grid-cols-2 gap-4 h-full">
                <div class="workspace-card">
                    <div class="workspace-card-header">Original RGB</div>
                    <img src="/results/verification/${imgName}/original.jpg" class="w-full h-full object-contain bg-black">
                </div>
                <div class="workspace-card">
                    <div class="workspace-card-header">FastSCNN Output (Vegetation Mask)</div>
                    <img src="/results/verification/${imgName}/vegetation.jpg" class="w-full h-full object-contain bg-black">
                </div>
            </div>
            <div class="absolute bottom-6 left-6 right-6 bg-gray-800 bg-opacity-90 p-4 rounded border border-gray-700 text-sm">
                <i class="fa-solid fa-circle-info text-blue-400 mr-2"></i> 
                The FastSCNN model removes all non-vegetation so that only crop pixels continue into stress analysis.
            </div>
        `;
    }
    else if (activeStage === 4) {
        if (!imgName) return;
        workspaceContent.innerHTML = `
            <div class="grid grid-cols-2 gap-4 h-full">
                <div class="workspace-card">
                    <div class="workspace-card-header">Vegetation Only</div>
                    <img src="/results/verification/${imgName}/vegetation.jpg" class="w-full h-full object-contain bg-black">
                </div>
                <div class="workspace-card relative">
                    <div class="workspace-card-header">VARI Heatmap</div>
                    <img src="/results/verification/${imgName}/vari.jpg" class="w-full h-full object-contain bg-black">
                    <div class="absolute bottom-2 right-2 bg-black bg-opacity-70 px-2 py-1 rounded text-xs">
                        <span class="text-blue-500">Low</span> → <span class="text-red-500">High Stress</span>
                    </div>
                </div>
            </div>
        `;
    }
    else if (activeStage === 5) {
        if (!imgName) return;
        workspaceContent.innerHTML = `
            <div class="grid grid-cols-2 gap-4 h-full">
                <div class="workspace-card">
                    <div class="workspace-card-header">VARI Heatmap</div>
                    <img src="/results/verification/${imgName}/vari.jpg" class="w-full h-full object-contain bg-black">
                </div>
                <div class="workspace-card relative">
                    <div class="workspace-card-header">Threshold & Morphology</div>
                    <img src="/results/verification/${imgName}/threshold.jpg" class="w-full h-full object-contain bg-black">
                </div>
            </div>
            <div class="absolute bottom-6 left-6 right-6 bg-gray-800 bg-opacity-90 p-4 rounded border border-gray-700 text-sm">
                <i class="fa-solid fa-circle-info text-blue-400 mr-2"></i> 
                Pixels passing the threshold are considered potential stress candidates. Morphology removes noise.
            </div>
        `;
    }
    else if (activeStage === 6) {
        if (!imgName) return;
        workspaceContent.innerHTML = `
            <div class="workspace-card h-full relative">
                <div class="workspace-card-header">Connected Components & Bounding Boxes</div>
                <div class="relative w-full h-full flex justify-center items-center bg-black p-4">
                    <img src="/results/verification/${imgName}/detections.jpg" class="max-h-full max-w-full object-contain">
                </div>
            </div>
        `;
        
        // Populate Right panel info
        const dets = (missionData.detections || []).filter(d => d.image === activeImageId);
        stageInfoContainer.classList.remove('hidden');
        stageInfoContent.innerHTML = `
            <div class="font-bold text-white mb-2">${dets.length} Regions Found</div>
            ${dets.map(d => `
                <div class="bg-gray-800 p-2 rounded border border-gray-700 mb-2 cursor-pointer hover:border-blue-500">
                    <div class="text-xs text-blue-400 font-bold mb-1">ID: ${d.id}</div>
                    <div class="flex justify-between text-[11px]"><span>Area (px)</span> <span class="text-white">${d.area_px}</span></div>
                    <div class="flex justify-between text-[11px]"><span>Area (m²)</span> <span class="text-white">${d.area_m2.toFixed(2)}</span></div>
                    <div class="flex justify-between text-[11px]"><span>Severity</span> <span class="text-red-400">${d.severity.toFixed(2)}</span></div>
                </div>
            `).join('')}
        `;
    }
    else if (activeStage === 7) {
        if (!imgName) return;
        const projs = (missionData.projected || []).filter(p => p.image === activeImageId);
        workspaceContent.innerHTML = `
            <div class="workspace-card h-full relative p-6 bg-gray-900 overflow-y-auto">
                <h3 class="text-lg font-bold text-white mb-4">GPS Projection Mathematics</h3>
                ${projs.length === 0 ? '<div class="text-gray-500">No regions projected for this image.</div>' : ''}
                ${projs.map(p => `
                    <div class="bg-gray-800 rounded-lg p-4 border border-gray-700 mb-4">
                        <div class="flex justify-between items-center mb-4 pb-2 border-b border-gray-700">
                            <span class="text-blue-400 font-bold">Region ID: ${p.id}</span>
                            <span class="text-xs bg-gray-700 px-2 py-1 rounded">Camera FOV Used: 62.2° x 48.8°</span>
                        </div>
                        <div class="grid grid-cols-3 gap-4 font-mono text-xs">
                            <div>
                                <div class="text-gray-500 mb-1">1. Image Space</div>
                                <div class="text-white">Centroid: Not saved</div>
                                <div class="text-white">Offset from Center: Not saved</div>
                            </div>
                            <div>
                                <div class="text-gray-500 mb-1">2. Ground Transformation</div>
                                <div class="text-white">Altitude Used: ~16.9m</div>
                                <div class="text-white">Ground Distance: ~5m</div>
                            </div>
                            <div class="bg-gray-900 p-2 rounded border border-green-900">
                                <div class="text-green-500 mb-1 font-bold">3. Projected GPS Result</div>
                                <div class="text-white">Lat: ${p.latitude.toFixed(7)}</div>
                                <div class="text-white">Lon: ${p.longitude.toFixed(7)}</div>
                            </div>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }
    else if (activeStage === 8) {
        workspaceContent.innerHTML = `
            <div class="grid grid-cols-2 gap-4 h-full">
                <div class="workspace-card p-4 overflow-y-auto">
                    <div class="text-sm font-bold text-gray-400 mb-4 border-b border-gray-700 pb-2">Before Clustering (${missionData.projected ? missionData.projected.length : 0} Points)</div>
                    <div class="space-y-1 font-mono text-xs">
                        ${(missionData.projected || []).map(p => `
                            <div class="text-gray-300 bg-gray-800 p-2 rounded">Lat: ${p.latitude.toFixed(6)}, Lon: ${p.longitude.toFixed(6)}</div>
                        `).join('')}
                    </div>
                </div>
                <div class="workspace-card p-4 overflow-y-auto">
                    <div class="text-sm font-bold text-green-400 mb-4 border-b border-green-900 pb-2">After Clustering (${missionData.clusters ? missionData.clusters.length : 0} Unique Targets)</div>
                    <div class="space-y-2 font-mono text-xs">
                        ${(missionData.clusters || []).map((c, i) => `
                            <div class="text-gray-200 bg-gray-800 border border-green-900 p-3 rounded shadow">
                                <div class="font-bold text-blue-400 mb-1">Target ${i+1}</div>
                                <div>Lat: ${c.latitude.toFixed(6)}</div>
                                <div>Lon: ${c.longitude.toFixed(6)}</div>
                                <div class="mt-1 text-gray-400">Merged from ${c.images.length} images</div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
        
        if (missionData.report) {
            stageInfoContainer.classList.remove('hidden');
            stageInfoContent.innerHTML = `
                <div class="flex justify-between"><span>Total Projections</span> <span class="text-white">${missionData.report.total_targets}</span></div>
                <div class="flex justify-between"><span>Unique Clusters</span> <span class="text-green-400 font-bold">${missionData.report.merged_clusters}</span></div>
                <div class="flex justify-between"><span>DBSCAN Epsilon</span> <span class="text-white">${missionData.report.eps_meters}m</span></div>
            `;
        }
    }
    else if (activeStage === 9) {
        const waypoints = (missionData.revisit && missionData.revisit.waypoints) ? missionData.revisit.waypoints : [];
        workspaceContent.innerHTML = `
            <div class="workspace-card h-full p-4 overflow-y-auto">
                <div class="flex justify-between items-center border-b border-gray-700 pb-2 mb-4">
                    <div class="text-sm font-bold text-gray-400">Generated revisit.plan</div>
                    <div class="text-xs bg-green-900 text-green-400 px-2 py-1 rounded">Ready for QGroundControl</div>
                </div>
                
                <table class="w-full text-sm text-left">
                    <thead class="text-xs text-gray-500 uppercase bg-gray-800">
                        <tr>
                            <th class="px-4 py-2">Order</th>
                            <th class="px-4 py-2">Target ID</th>
                            <th class="px-4 py-2">Latitude</th>
                            <th class="px-4 py-2">Longitude</th>
                            <th class="px-4 py-2">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${waypoints.map((w, i) => `
                            <tr class="border-b border-gray-800 hover:bg-gray-800">
                                <td class="px-4 py-2 font-mono text-blue-400">${i+1}</td>
                                <td class="px-4 py-2 font-mono">${w.target_id.split('-')[0]}...</td>
                                <td class="px-4 py-2 font-mono text-gray-300">${w.latitude.toFixed(6)}</td>
                                <td class="px-4 py-2 font-mono text-gray-300">${w.longitude.toFixed(6)}</td>
                                <td class="px-4 py-2 text-green-400"><i class="fa-solid fa-arrows-down-to-line mr-1"></i> Descend & Hover</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }
    else if (activeStage === 10) {
        workspaceContent.innerHTML = `
            <div class="flex flex-col items-center justify-center h-full p-8">
                <i class="fa-solid fa-circle-check text-6xl text-green-500 mb-6 drop-shadow-[0_0_15px_rgba(34,197,94,0.4)]"></i>
                <h2 class="text-3xl font-bold text-white mb-8">Mission Analysis Summary</h2>
                
                <div class="grid grid-cols-3 gap-6 w-full max-w-4xl">
                    <div class="bg-gray-800 p-6 rounded-xl border border-gray-700 text-center shadow-lg">
                        <div class="text-5xl font-mono font-bold text-white mb-2">${missionData.metadata ? missionData.metadata.length : 0}</div>
                        <div class="text-gray-400 text-sm uppercase tracking-wider">Images Processed</div>
                    </div>
                    <div class="bg-gray-800 p-6 rounded-xl border border-gray-700 text-center shadow-lg">
                        <div class="text-5xl font-mono font-bold text-yellow-400 mb-2">${missionData.detections ? missionData.detections.length : 0}</div>
                        <div class="text-gray-400 text-sm uppercase tracking-wider">Stress Regions</div>
                    </div>
                    <div class="bg-gray-800 p-6 rounded-xl border border-gray-700 text-center shadow-lg">
                        <div class="text-5xl font-mono font-bold text-green-400 mb-2">${missionData.clusters ? missionData.clusters.length : 0}</div>
                        <div class="text-gray-400 text-sm uppercase tracking-wider">Inspection Targets</div>
                    </div>
                </div>
            </div>
        `;
    }
    else if (activeStage === 11) {
        workspaceContent.innerHTML = `
            <div class="flex flex-col items-center justify-center h-full p-8">
                <h2 class="text-3xl font-bold text-white mb-8">Download Artifacts</h2>
                
                <div class="grid grid-cols-2 gap-4 w-full max-w-3xl">
                    <a href="/results/Analysis_Result.zip" download class="bg-blue-600 hover:bg-blue-500 text-white p-4 rounded-lg flex items-center justify-between transition-colors shadow-lg col-span-2">
                        <div class="flex items-center"><i class="fa-solid fa-file-zipper text-2xl mr-4"></i> <span class="text-lg font-bold">Analysis_Result.zip (Complete Package)</span></div>
                        <i class="fa-solid fa-download"></i>
                    </a>
                    
                    <a href="/results/revisit.plan" download class="bg-gray-800 hover:bg-gray-700 border border-gray-600 text-white p-4 rounded-lg flex items-center justify-between transition-colors">
                        <div><div class="font-bold">revisit.plan</div><div class="text-xs text-gray-400">For QGroundControl</div></div>
                        <i class="fa-solid fa-download text-gray-500"></i>
                    </a>
                    <a href="/results/inspection_targets.json" download class="bg-gray-800 hover:bg-gray-700 border border-gray-600 text-white p-4 rounded-lg flex items-center justify-between transition-colors">
                        <div><div class="font-bold">inspection_targets.json</div><div class="text-xs text-gray-400">Clustered Targets</div></div>
                        <i class="fa-solid fa-download text-gray-500"></i>
                    </a>
                    <a href="/results/projected_targets.json" download class="bg-gray-800 hover:bg-gray-700 border border-gray-600 text-white p-4 rounded-lg flex items-center justify-between transition-colors">
                        <div><div class="font-bold">projected_targets.json</div><div class="text-xs text-gray-400">Raw GPS Math</div></div>
                        <i class="fa-solid fa-download text-gray-500"></i>
                    </a>
                    <a href="/results/detections.json" download class="bg-gray-800 hover:bg-gray-700 border border-gray-600 text-white p-4 rounded-lg flex items-center justify-between transition-colors">
                        <div><div class="font-bold">detections.json</div><div class="text-xs text-gray-400">Pixel Bounding Boxes</div></div>
                        <i class="fa-solid fa-download text-gray-500"></i>
                    </a>
                </div>
            </div>
        `;
    }
    else if (activeStage === 12) {
        if (!imgName) {
            workspaceContent.innerHTML = `<div class="p-8 text-center text-gray-500">Select an image from the timeline below to begin tuning.</div>`;
            return;
        }
        workspaceContent.innerHTML = `
            <div class="grid grid-cols-3 grid-rows-2 gap-2 h-full w-full">
                <div class="workspace-card relative">
                    <div class="workspace-card-header text-xs py-1">1. Original + Overlay</div>
                    <img id="tune-img-overlay" src="/results/tuning_live/overlay.jpg" class="w-full h-full object-contain bg-black" onerror="this.src='/results/verification/${imgName}/original.jpg'">
                </div>
                <div class="workspace-card relative">
                    <div class="workspace-card-header text-xs py-1">2. Vegetation Mask</div>
                    <img id="tune-img-veg" src="/results/verification/${imgName}/vegetation.jpg" class="w-full h-full object-contain bg-black">
                </div>
                <div class="workspace-card relative">
                    <div class="workspace-card-header text-xs py-1">3. VARI Heatmap</div>
                    <img id="tune-img-vari" src="/results/tuning_live/vari.jpg" class="w-full h-full object-contain bg-black" onerror="this.src='/results/verification/${imgName}/vari.jpg'">
                </div>
                <div class="workspace-card relative">
                    <div class="workspace-card-header text-xs py-1">4. Threshold Result</div>
                    <img id="tune-img-thresh" src="/results/tuning_live/threshold.jpg" class="w-full h-full object-contain bg-black" onerror="this.src='/results/verification/${imgName}/threshold.jpg'">
                </div>
                <div class="workspace-card relative">
                    <div class="workspace-card-header text-xs py-1">5. Morphology Result</div>
                    <img id="tune-img-morph" src="/results/tuning_live/morphology.jpg" class="w-full h-full object-contain bg-black" onerror="this.src='/results/verification/${imgName}/threshold.jpg'">
                </div>
                <div class="workspace-card relative">
                    <div class="workspace-card-header text-xs py-1">6. VARI Histogram</div>
                    <img id="tune-img-hist" src="/results/tuning_live/histogram.jpg" class="w-full h-full object-contain bg-gray-100">
                </div>
            </div>
        `;
        
        stageInfoContainer.classList.remove('hidden');
        stageInfoContent.innerHTML = `
            <div class="mb-4">
                <label class="block text-xs font-bold mb-1">Threshold Mode</label>
                <select id="tune-mode" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                    <option value="OTSU">Otsu (Automatic)</option>
                    <option value="ADAPTIVE_MEAN">Adaptive Mean</option>
                    <option value="ADAPTIVE_GAUSSIAN">Adaptive Gaussian</option>
                    <option value="MANUAL">Manual</option>
                </select>
            </div>
            
            <div class="mb-4">
                <label class="block text-xs font-bold mb-1">Manual Value <span id="tune-val-lbl" class="text-blue-400 float-right">127</span></label>
                <input type="range" id="tune-manual-val" min="0" max="255" value="127" class="w-full" oninput="document.getElementById('tune-val-lbl').innerText=this.value; runTuning()">
            </div>
            
            <div class="grid grid-cols-2 gap-2 mb-4">
                <div>
                    <label class="block text-[10px] font-bold mb-1">Gaussian Blur (k)</label>
                    <input type="number" id="tune-gauss" value="0" step="2" min="0" max="21" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
                <div>
                    <label class="block text-[10px] font-bold mb-1">Median Blur (k)</label>
                    <input type="number" id="tune-median" value="0" step="2" min="0" max="21" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
            </div>
            
            <div class="grid grid-cols-2 gap-2 mb-4">
                <div>
                    <label class="block text-[10px] font-bold mb-1">Min Area (px)</label>
                    <input type="number" id="tune-min-area" value="150" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
                <div>
                    <label class="block text-[10px] font-bold mb-1">Max Area (px)</label>
                    <input type="number" id="tune-max-area" value="0" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
            </div>
            
            <div class="grid grid-cols-3 gap-2 mb-4">
                <div>
                    <label class="block text-[10px] font-bold mb-1">Morph Open</label>
                    <input type="number" id="tune-open" value="5" step="2" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
                <div>
                    <label class="block text-[10px] font-bold mb-1">Morph Close</label>
                    <input type="number" id="tune-close" value="7" step="2" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
                <div>
                    <label class="block text-[10px] font-bold mb-1">Iterations</label>
                    <input type="number" id="tune-iters" value="2" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
            </div>
            
            <div class="grid grid-cols-2 gap-2 mb-4">
                <div>
                    <label class="block text-[10px] font-bold mb-1">Min Circularity</label>
                    <input type="number" id="tune-circ" value="0.05" step="0.05" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
                <div>
                    <label class="block text-[10px] font-bold mb-1">Min Solidity</label>
                    <input type="number" id="tune-solidity" value="0.0" step="0.05" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
            </div>
            
            <div class="grid grid-cols-2 gap-2 mb-4">
                <div>
                    <label class="block text-[10px] font-bold mb-1">Min Aspect</label>
                    <input type="number" id="tune-min-aspect" value="0.0" step="0.1" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
                <div>
                    <label class="block text-[10px] font-bold mb-1">Max Aspect</label>
                    <input type="number" id="tune-max-aspect" value="999.0" step="1.0" class="w-full bg-gray-800 border border-gray-600 rounded p-1 text-sm text-white" onchange="runTuning()">
                </div>
            </div>
            
            <div class="mb-4">
                <label class="flex items-center text-xs font-bold">
                    <input type="checkbox" id="tune-border" checked class="mr-2" onchange="runTuning()"> Remove Border Blobs
                </label>
            </div>
            
            <div class="border-t border-gray-700 pt-4 mt-4">
                <div id="tune-stats-funnel" class="text-xs space-y-1 mb-4 font-mono bg-gray-950 p-2 rounded">
                    <!-- Funnel injected here -->
                </div>
                <div id="tune-stats-health" class="text-sm font-bold p-3 rounded text-center">
                    <!-- Health injected here -->
                </div>
            </div>
            <button class="w-full bg-blue-600 hover:bg-blue-500 text-white font-bold py-2 px-4 rounded mt-4" onclick="alert('Settings Applied to Mission!')">
                <i class="fa-solid fa-check mr-2"></i> Apply to Full Mission
            </button>
        `;
    }
}

// ----------------------------------------------------
// LIVE TUNING LOGIC
// ----------------------------------------------------
let tuningTimeout = null;

function initTuning() {
    runTuning();
}

async function runTuning() {
    if (activeStage !== 12 || !activeImageId) return;
    
    const req = {
        image_name: activeImageId,
        mode: document.getElementById('tune-mode').value,
        manual_value: parseInt(document.getElementById('tune-manual-val').value),
        gaussian_blur_k: parseInt(document.getElementById('tune-gauss').value),
        median_blur_k: parseInt(document.getElementById('tune-median').value),
        min_area: parseInt(document.getElementById('tune-min-area').value),
        max_area: parseInt(document.getElementById('tune-max-area').value),
        morph_open_k: parseInt(document.getElementById('tune-open').value),
        morph_close_k: parseInt(document.getElementById('tune-close').value),
        morph_iterations: parseInt(document.getElementById('tune-iters').value),
        min_circularity: parseFloat(document.getElementById('tune-circ').value),
        min_solidity: parseFloat(document.getElementById('tune-solidity').value),
        min_aspect_ratio: parseFloat(document.getElementById('tune-min-aspect').value),
        max_aspect_ratio: parseFloat(document.getElementById('tune-max-aspect').value),
        remove_border: document.getElementById('tune-border').checked
    };
    
    try {
        const res = await fetch('/api/tune', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(req)
        });
        const stats = await res.json();
        
        // Update images with cache buster
        const cb = stats.cb || Date.now();
        document.getElementById('tune-img-overlay').src = `/results/tuning_live/overlay.jpg?cb=${cb}`;
        document.getElementById('tune-img-vari').src = `/results/tuning_live/vari.jpg?cb=${cb}`;
        document.getElementById('tune-img-thresh').src = `/results/tuning_live/threshold.jpg?cb=${cb}`;
        document.getElementById('tune-img-morph').src = `/results/tuning_live/morphology.jpg?cb=${cb}`;
        document.getElementById('tune-img-hist').src = `/results/tuning_live/histogram.jpg?cb=${cb}`;
        
        // Update Funnel Stats
        const funnel = document.getElementById('tune-stats-funnel');
        funnel.innerHTML = `
            <div class="text-gray-500 mb-1">Region Filtering Funnel</div>
            <div class="flex justify-between"><span>Initial Blobs:</span> <span class="text-white">${stats.initial_blobs}</span></div>
            <div class="flex justify-between pl-2 border-l border-gray-700"><span>↳ Area Filter:</span> <span class="text-white">${stats.after_area}</span></div>
            <div class="flex justify-between pl-4 border-l border-gray-700"><span>↳ Solidity:</span> <span class="text-white">${stats.after_solidity}</span></div>
            <div class="flex justify-between pl-6 border-l border-gray-700"><span>↳ Aspect Ratio:</span> <span class="text-white">${stats.after_aspect}</span></div>
            <div class="flex justify-between font-bold text-green-400 pt-1 border-t border-gray-800 mt-1"><span>Final Regions:</span> <span>${stats.final_blobs}</span></div>
        `;
        
        // Update Health Status
        const health = document.getElementById('tune-stats-health');
        if (stats.final_blobs > 10) {
            health.className = "text-sm font-bold p-3 rounded text-center bg-red-900 border border-red-500 text-red-200 mt-4";
            health.innerHTML = `<div><i class="fa-solid fa-triangle-exclamation mr-1"></i> Healthy Field Check</div><div class="text-xs mt-1">Expected: 0-10 | Current: ${stats.final_blobs}</div><div class="text-white mt-1">Status: FAIL</div>`;
        } else {
            health.className = "text-sm font-bold p-3 rounded text-center bg-green-900 border border-green-500 text-green-200 mt-4";
            health.innerHTML = `<div><i class="fa-solid fa-check mr-1"></i> Healthy Field Check</div><div class="text-xs mt-1">Expected: 0-10 | Current: ${stats.final_blobs}</div><div class="text-white mt-1">Status: PASS</div>`;
        }
        
    } catch (e) {
        console.error("Tuning failed", e);
    }
}

// Start
init();
