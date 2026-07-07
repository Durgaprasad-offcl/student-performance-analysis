// SPA JavaScript Engine - Student Performance AI Platform

// 1. Application State
const state = {
    token: localStorage.getItem("token") || null,
    user: null, // Holds id, username, role, linked_student_id
    currentView: "dashboard",
    classes: [],
    subjects: [],
    students: [],
    charts: {}, // References to ApexCharts instances for cleanup
    predictionDetails: null, // Cached student prediction response
    activeExplanationSubjId: null // Active subject tab in XAI view
};

const API_BASE = "/api";

// 2. Initial Setup on Page Load
document.addEventListener("DOMContentLoaded", () => {
    initApp();
    setupEventListeners();
});

function initApp() {
    if (state.token) {
        fetchCurrentUser().then(success => {
            if (success) {
                showApp();
            } else {
                showLogin();
            }
        });
    } else {
        showLogin();
    }
}

// 3. REST Client Helper
async function apiFetch(endpoint, options = {}) {
    const headers = { ...options.headers };
    if (state.token) {
        headers["Authorization"] = `Bearer ${state.token}`;
    }
    
    if (options.body && !(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
        if (typeof options.body === "object") {
            options.body = JSON.stringify(options.body);
        }
    }

    try {
        const response = await fetch(`${API_BASE}${endpoint}`, { ...options, headers });
        
        if (response.status === 401) {
            // Unauthorized, force logout
            handleLogout();
            showToast("Session expired. Please sign in again.", "error");
            throw new Error("Unauthorized");
        }
        
        if (!response.ok) {
            const errData = await response.json().catch(() => ({ detail: "Request failed" }));
            throw new Error(errData.detail || `HTTP Error ${response.status}`);
        }
        
        // Handle file download streams
        const contentType = response.headers.get("content-type");
        if (contentType && (contentType.includes("application/pdf") || contentType.includes("text/csv"))) {
            return response;
        }

        return await response.json();
    } catch (err) {
        console.error(`API Fetch Error [${endpoint}]:`, err);
        throw err;
    }
}

// 4. Authentication Logic
async function fetchCurrentUser() {
    try {
        const userData = await apiFetch("/auth/me");
        state.user = userData;
        return true;
    } catch (err) {
        return false;
    }
}

function showLogin() {
    document.getElementById("login-overlay").style.display = "flex";
    document.getElementById("app-container").style.display = "none";
}

function showApp() {
    document.getElementById("login-overlay").style.display = "none";
    document.getElementById("app-container").style.display = "grid";
    
    // Set user profile footer card details
    document.getElementById("user-display-name").innerText = state.user.username;
    document.getElementById("user-display-role").innerText = state.user.role;
    document.getElementById("avatar-letter").innerText = state.user.username.charAt(0).toUpperCase();

    // Role-based Layout Adjustments (Hide/Show sidebar options)
    adjustLayoutByRole();
    
    // Pre-load lookup values (classes and subjects)
    loadMetadata().then(() => {
        // Go to default dashboard or prediction page depending on role
        if (state.user.role in { student: 1, parent: 1 }) {
            switchView("predictions");
        } else {
            switchView("dashboard");
        }
    });
}

function adjustLayoutByRole() {
    const isTeacherAdmin = state.user.role === "admin" || state.user.role === "teacher";
    
    // Sidebar view restrictions
    document.querySelectorAll(".role-restricted").forEach(el => {
        if (el.classList.contains("teacher-admin")) {
            el.style.display = isTeacherAdmin ? "block" : "none";
        }
    });
    
    // Adjust selector boxes in prediction page
    const studentSelector = document.getElementById("predict-student-selector-box");
    if (isTeacherAdmin) {
        studentSelector.style.display = "flex";
    } else {
        studentSelector.style.display = "none";
    }
}

async function loadMetadata() {
    try {
        state.classes = await apiFetch("/metadata/classes");
        state.subjects = await apiFetch("/metadata/subjects");
        
        // Populate global dropdown filters
        populateDropdowns();
    } catch (err) {
        showToast("Failed to load metadata constraints", "error");
    }
}

function populateDropdowns() {
    // Populate classes filters
    const classFilters = [
        document.getElementById("students-class-filter"),
        document.getElementById("student-class-field"),
        document.getElementById("attendance-class-select"),
        document.getElementById("marks-class-select"),
        document.getElementById("report-class-select")
    ];

    classFilters.forEach(select => {
        if (!select) return;
        
        // Clear except first if it's an optional filter
        const hasAllOption = select.id === "students-class-filter";
        select.innerHTML = hasAllOption ? '<option value="">All Class Sections</option>' : '';
        
        state.classes.forEach(c => {
            select.innerHTML += `<option value="${c.id}">${c.class_name}</option>`;
        });
    });

    // Populate subjects filters
    const subjectFilters = [
        document.getElementById("attendance-subject-select"),
        document.getElementById("marks-subject-select")
    ];

    subjectFilters.forEach(select => {
        if (!select) return;
        select.innerHTML = "";
        state.subjects.forEach(s => {
            select.innerHTML += `<option value="${s.id}">${s.subject_name}</option>`;
        });
    });
}

// 5. Views Management & Routing
function switchView(viewName) {
    state.currentView = viewName;
    
    // Toggle active sidebar link
    document.querySelectorAll(".sidebar-nav li").forEach(li => {
        if (li.getAttribute("data-view") === viewName) {
            li.classList.add("active");
        } else {
            li.classList.remove("active");
        }
    });

    // Switch panels
    document.querySelectorAll(".view-panel").forEach(panel => {
        if (panel.id === `view-${viewName}`) {
            panel.classList.add("active");
        } else {
            panel.classList.remove("active");
        }
    });

    // Load view data
    loadViewData(viewName);
}

function loadViewData(viewName) {
    // Title/Subtitle updates
    const title = document.getElementById("view-title");
    const subtitle = document.getElementById("view-subtitle");
    
    switch (viewName) {
        case "dashboard":
            title.innerText = "Dashboard Analytics";
            subtitle.innerText = "Real-time statistics & class-wide risk indicators";
            loadDashboardData();
            break;
        case "students":
            title.innerText = "Students Database";
            subtitle.innerText = "Manage student profiles and enrollment records";
            loadStudentsData();
            break;
        case "attendance":
            title.innerText = "Attendance Logging";
            subtitle.innerText = "Record and update daily classroom attendance sheets";
            resetAttendanceSheet();
            break;
        case "marks":
            title.innerText = "Exam Marks Roll";
            subtitle.innerText = "Log academic grades and mark sheets for terms";
            resetMarksSheet();
            break;
        case "predictions":
            title.innerText = "AI Predictions Center";
            subtitle.innerText = "AI grade estimations, pass probabilities, and SHAP factors";
            loadPredictionsData();
            break;
        case "registry":
            title.innerText = "Model Registry (MLOps-lite)";
            subtitle.innerText = "Review validation models, metrics, and trigger retrains";
            loadRegistryData();
            break;
        case "reports":
            title.innerText = "Export Reports Center";
            subtitle.innerText = "Download printable PDF report cards and CSV class spreadsheets";
            loadReportsData();
            break;
    }
}

// 6. View Specific Functions

// --- DASHBOARD ---
async function loadDashboardData() {
    try {
        const stats = await apiFetch("/metadata/dashboard-stats");
        
        document.getElementById("kpi-students").innerText = stats.total_students;
        document.getElementById("kpi-classes").innerText = stats.total_classes;
        document.getElementById("kpi-attendance").innerText = `${stats.overall_attendance}%`;
        document.getElementById("kpi-marks").innerText = `${stats.overall_marks_avg}%`;
        document.getElementById("kpi-risk").innerText = stats.high_risk_students;

        // Fetch all students for charts plotting
        const allStudents = await apiFetch("/students");
        
        // Match prediction items for plotting
        const plotData = [];
        for (const s of allStudents.slice(0, 30)) { // Limit to 30 for performance & visual clarity in scatter
            const pred = await apiFetch(`/predictions/student/${s.id}`).catch(() => null);
            if (pred) {
                plotData.push({
                    name: s.name,
                    attendance: pred.attendance_percentage,
                    grade: pred.predicted_grade,
                    risk: pred.risk_score
                });
            }
        }

        renderDashboardCharts(plotData);
    } catch (err) {
        showToast("Error retrieving dashboard KPIs", "error");
    }
}

function renderDashboardCharts(plotData) {
    // Cleanup previous charts
    if (state.charts.gradesDist) state.charts.gradesDist.destroy();
    if (state.charts.correlation) state.charts.correlation.destroy();

    // 1. Grade distribution (Column chart)
    const grades = plotData.map(d => Math.round(d.grade));
    // Count frequencies in brackets (0-40, 40-60, 60-70, 70-80, 80-90, 90-100)
    const brackets = { "Fail (<40)": 0, "Average (40-60)": 0, "Satisfactory (60-75)": 0, "Excellent (75-90)": 0, "Topper (>90)": 0 };
    
    grades.forEach(g => {
        if (g < 40) brackets["Fail (<40)"]++;
        else if (g < 60) brackets["Average (40-60)"]++;
        else if (g < 75) brackets["Satisfactory (60-75)"]++;
        else if (g < 90) brackets["Excellent (75-90)"]++;
        else brackets["Topper (>90)"]++;
    });

    const gradesDistOptions = {
        series: [{
            name: 'Students Count',
            data: Object.values(brackets)
        }],
        chart: {
            type: 'bar',
            height: 300,
            toolbar: { show: false },
            background: 'transparent'
        },
        theme: { mode: 'dark' },
        colors: ['#3b82f6'],
        plotOptions: {
            bar: {
                borderRadius: 6,
                columnWidth: '50%',
            }
        },
        dataLabels: { enabled: false },
        xaxis: {
            categories: Object.keys(brackets),
            labels: { style: { colors: '#94a3b8' } }
        },
        yaxis: {
            title: { text: 'Students Count', style: { color: '#94a3b8' } },
            labels: { style: { colors: '#94a3b8' } }
        },
        grid: { borderColor: 'rgba(255,255,255,0.05)' }
    };

    state.charts.gradesDist = new ApexCharts(document.getElementById("chart-grades-dist"), gradesDistOptions);
    state.charts.gradesDist.render();

    // 2. Correlation (Scatter Plot)
    const scatterSeries = plotData.map(d => [parseFloat(d.attendance.toFixed(1)), parseFloat(d.grade.toFixed(1))]);
    
    const correlationOptions = {
        series: [{
            name: 'Students',
            data: scatterSeries
        }],
        chart: {
            height: 300,
            type: 'scatter',
            zoom: { enabled: false },
            toolbar: { show: false },
            background: 'transparent'
        },
        theme: { mode: 'dark' },
        colors: ['#10b981'],
        xaxis: {
            tickAmount: 5,
            min: 40,
            max: 100,
            title: { text: 'Attendance Percentage (%)', style: { color: '#94a3b8' } },
            labels: { style: { colors: '#94a3b8' } }
        },
        yaxis: {
            tickAmount: 5,
            min: 20,
            max: 100,
            title: { text: 'Predicted Grade (%)', style: { color: '#94a3b8' } },
            labels: { style: { colors: '#94a3b8' } }
        },
        grid: { borderColor: 'rgba(255,255,255,0.05)' },
        tooltip: {
            custom: function({ series, seriesIndex, dataPointIndex, w }) {
                const item = plotData[dataPointIndex];
                if (!item) return '';
                return `<div class="chart-tooltip glass">
                    <strong>${item.name}</strong><br/>
                    Attendance: ${item.attendance.toFixed(1)}%<br/>
                    Predicted Grade: ${item.grade.toFixed(1)}%<br/>
                    Risk Index: ${item.risk.toFixed(1)}%
                </div>`;
            }
        }
    };

    state.charts.correlation = new ApexCharts(document.getElementById("chart-correlation"), correlationOptions);
    state.charts.correlation.render();
}

// --- STUDENTS ---
async function loadStudentsData() {
    try {
        const classFilter = document.getElementById("students-class-filter").value;
        const searchQuery = document.getElementById("students-search").value;
        
        let endpoint = "/students";
        const params = [];
        if (classFilter) params.push(`class_id=${classFilter}`);
        if (searchQuery) params.push(`search=${searchQuery}`);
        
        if (params.length > 0) {
            endpoint += "?" + params.join("&");
        }

        const students = await apiFetch(endpoint);
        renderStudentsTable(students);
    } catch (err) {
        showToast("Error retrieving student list", "error");
    }
}

function renderStudentsTable(students) {
    const tbody = document.getElementById("students-table-body");
    tbody.innerHTML = "";
    
    if (students.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align: center;" class="text-secondary">No students matching criteria</td></tr>';
        return;
    }

    const isTeacherAdmin = state.user.role === "admin" || state.user.role === "teacher";

    students.forEach(s => {
        let actionBtn = "";
        if (isTeacherAdmin) {
            actionBtn = `<button class="btn btn-secondary btn-icon" onclick="openEditStudent(${s.id}, '${s.name}', ${s.class_id}, '${s.guardian_name}', '${s.guardian_email}')"><i class="fa-solid fa-pen"></i></button>`;
            if (state.user.role === "admin") {
                actionBtn += ` <button class="btn btn-danger btn-icon" onclick="deleteStudent(${s.id})"><i class="fa-solid fa-trash"></i></button>`;
            }
        } else {
            actionBtn = `<span class="text-muted">No Actions</span>`;
        }

        tbody.innerHTML += `
            <tr>
                <td>${s.id}</td>
                <td><strong>${s.name}</strong></td>
                <td><span class="profile-tag">${s.class_name}</span></td>
                <td>${s.guardian_name}</td>
                <td><a href="mailto:${s.guardian_email}" style="color: var(--primary-color); text-decoration: none;">${s.guardian_email}</a></td>
                <td>${new Date(s.enrollment_date).toLocaleDateString()}</td>
                <td class="actions-col ${isTeacherAdmin ? '' : 'd-none'}">${actionBtn}</td>
            </tr>
        `;
    });
    
    // Toggle actions header visibility
    document.querySelectorAll(".actions-col").forEach(el => {
        el.style.display = isTeacherAdmin ? "table-cell" : "none";
    });
}

function openAddStudent() {
    document.getElementById("student-modal-title").innerText = "Add Student Profile";
    document.getElementById("student-id-field").value = "";
    document.getElementById("student-name-field").value = "";
    document.getElementById("student-guardian-field").value = "";
    document.getElementById("student-email-field").value = "";
    
    // Set default class select
    if (state.classes.length > 0) {
        document.getElementById("student-class-field").value = state.classes[0].id;
    }
    
    document.getElementById("student-modal").style.display = "flex";
}

function openEditStudent(id, name, classId, guardianName, guardianEmail) {
    document.getElementById("student-modal-title").innerText = "Edit Student Profile";
    document.getElementById("student-id-field").value = id;
    document.getElementById("student-name-field").value = name;
    document.getElementById("student-class-field").value = classId;
    document.getElementById("student-guardian-field").value = guardianName;
    document.getElementById("student-email-field").value = guardianEmail;
    
    document.getElementById("student-modal").style.display = "flex";
}

async function saveStudent(e) {
    e.preventDefault();
    const id = document.getElementById("student-id-field").value;
    const studentData = {
        name: document.getElementById("student-name-field").value,
        class_id: parseInt(document.getElementById("student-class-field").value),
        guardian_name: document.getElementById("student-guardian-field").value,
        guardian_email: document.getElementById("student-email-field").value
    };

    try {
        if (id) {
            // Edit
            await apiFetch(`/students/${id}`, { method: "PUT", body: studentData });
            showToast("Student profile updated successfully", "success");
        } else {
            // Add
            await apiFetch("/students", { method: "POST", body: studentData });
            showToast("Student profile created successfully", "success");
        }
        document.getElementById("student-modal").style.display = "none";
        loadStudentsData();
    } catch (err) {
        showToast(err.message, "error");
    }
}

async function deleteStudent(id) {
    if (!confirm("Are you sure you want to delete this student profile? This will remove all associated marks and attendance records.")) {
        return;
    }
    try {
        await apiFetch(`/students/${id}`, { method: "DELETE" });
        showToast("Student deleted", "success");
        loadStudentsData();
    } catch (err) {
        showToast("Failed to delete student", "error");
    }
}

// --- ATTENDANCE ---
function resetAttendanceSheet() {
    document.getElementById("attendance-sheet-box").style.display = "none";
    document.getElementById("attendance-date-select").valueAsDate = new Date();
}

async function loadAttendanceSheet() {
    const classId = document.getElementById("attendance-class-select").value;
    const subjectId = document.getElementById("attendance-subject-select").value;
    const logDate = document.getElementById("attendance-date-select").value;

    if (!classId || !subjectId || !logDate) {
        showToast("Please choose class, subject, and date first.", "info");
        return;
    }

    try {
        // Fetch students in class
        const students = await apiFetch(`/students?class_id=${classId}`);
        // Fetch existing attendance records
        // To find existing logs, we iterate and match, or fetch all attendance logs for students in class
        // Since sqlite lookup by student is fast, we will populate the table and pull status if present
        const tbody = document.getElementById("attendance-table-body");
        tbody.innerHTML = "";
        
        if (students.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" style="text-align: center;" class="text-secondary">No students enrolled in this section</td></tr>';
            document.getElementById("attendance-sheet-box").style.display = "block";
            return;
        }

        for (const s of students) {
            // Check existing
            const logs = await apiFetch(`/attendance/student/${s.id}?subject_id=${subjectId}`);
            const matchingLog = logs.find(l => l.date === logDate);
            const status = matchingLog ? matchingLog.status : "Present"; // Default present

            tbody.innerHTML += `
                <tr>
                    <td>${s.id}</td>
                    <td><strong>${s.name}</strong></td>
                    <td style="text-align: center;">
                        <div class="attendance-radio-group">
                            <input type="radio" name="att-${s.id}" id="present-${s.id}" value="Present" ${status === 'Present' ? 'checked' : ''}>
                            <label for="present-${s.id}">Present</label>
                        </div>
                    </td>
                    <td style="text-align: center;">
                        <div class="attendance-radio-group">
                            <input type="radio" name="att-${s.id}" id="late-${s.id}" value="Late" ${status === 'Late' ? 'checked' : ''}>
                            <label for="late-${s.id}">Late</label>
                        </div>
                    </td>
                    <td style="text-align: center;">
                        <div class="attendance-radio-group">
                            <input type="radio" name="att-${s.id}" id="absent-${s.id}" value="Absent" ${status === 'Absent' ? 'checked' : ''}>
                            <label for="absent-${s.id}">Absent</label>
                        </div>
                    </td>
                </tr>
            `;
        }

        document.getElementById("attendance-sheet-box").style.display = "block";
    } catch (err) {
        showToast("Failed to load attendance sheet", "error");
    }
}

async function saveAttendanceSheet() {
    const classId = document.getElementById("attendance-class-select").value;
    const subjectId = parseInt(document.getElementById("attendance-subject-select").value);
    const logDate = document.getElementById("attendance-date-select").value;

    const tbody = document.getElementById("attendance-table-body");
    const rows = tbody.querySelectorAll("tr");
    
    const records = [];
    rows.forEach(row => {
        const studentId = parseInt(row.cells[0].innerText);
        if (isNaN(studentId)) return;
        
        const status = row.querySelector(`input[name="att-${studentId}"]:checked`).value;
        records.push({
            student_id: studentId,
            subject_id: subjectId,
            date: logDate,
            status: status
        });
    });

    try {
        await apiFetch("/attendance/bulk", {
            method: "POST",
            body: { records }
        });
        showToast("Attendance sheet saved successfully", "success");
    } catch (err) {
        showToast("Failed to save attendance sheet", "error");
    }
}

// --- MARKS ---
function resetMarksSheet() {
    document.getElementById("marks-sheet-box").style.display = "none";
}

async function loadMarksList() {
    const classId = document.getElementById("marks-class-select").value;
    const subjectId = document.getElementById("marks-subject-select").value;
    const examType = document.getElementById("marks-exam-select").value;

    if (!classId || !subjectId || !examType) {
        showToast("Please select class, subject, and exam type first.", "info");
        return;
    }

    try {
        const students = await apiFetch(`/students?class_id=${classId}`);
        const tbody = document.getElementById("marks-table-body");
        tbody.innerHTML = "";
        
        if (students.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" style="text-align: center;" class="text-secondary">No students enrolled in this section</td></tr>';
            document.getElementById("marks-sheet-box").style.display = "block";
            return;
        }

        for (const s of students) {
            // Check existing marks
            const marksList = await apiFetch(`/marks/student/${s.id}?subject_id=${subjectId}`);
            const matchingMark = marksList.find(m => m.exam_type === examType);
            const scoreVal = matchingMark ? matchingMark.marks_obtained : "";

            tbody.innerHTML += `
                <tr>
                    <td>${s.id}</td>
                    <td><strong>${s.name}</strong></td>
                    <td>
                        <input type="number" step="0.1" min="0" max="100" class="marks-input" id="score-${s.id}" value="${scoreVal}" placeholder="-">
                    </td>
                    <td>100.0</td>
                </tr>
            `;
        }
        document.getElementById("marks-sheet-box").style.display = "block";
    } catch (err) {
        showToast("Failed to load marks list", "error");
    }
}

async function saveMarksSheet() {
    const subjectId = parseInt(document.getElementById("marks-subject-select").value);
    const examType = document.getElementById("marks-exam-select").value;
    const dateToday = new Date().toISOString().split("T")[0]; // Use today for score log timestamp

    const tbody = document.getElementById("marks-table-body");
    const rows = tbody.querySelectorAll("tr");
    
    const records = [];
    rows.forEach(row => {
        const studentId = parseInt(row.cells[0].innerText);
        if (isNaN(studentId)) return;
        
        const scoreInput = document.getElementById(`score-${studentId}`);
        if (scoreInput.value !== "") {
            records.push({
                student_id: studentId,
                subject_id: subjectId,
                exam_type: examType,
                marks_obtained: parseFloat(scoreInput.value),
                max_marks: 100.0,
                date: dateToday
            });
        }
    });

    if (records.length === 0) {
        showToast("No grades to commit. Input at least one score.", "info");
        return;
    }

    try {
        await apiFetch("/marks/bulk", {
            method: "POST",
            body: { records }
        });
        showToast("Grades successfully committed", "success");
    } catch (err) {
        showToast("Failed to save grade scores", "error");
    }
}

// --- PREDICTIONS CENTER ---
async function loadPredictionsData() {
    const isTeacherAdmin = state.user.role === "admin" || state.user.role === "teacher";
    
    if (isTeacherAdmin) {
        // Load student select dropdown list
        try {
            const list = await apiFetch("/students");
            const select = document.getElementById("predictions-student-select");
            select.innerHTML = '<option value="">Select a student to inspect predictions...</option>';
            list.forEach(s => {
                select.innerHTML += `<option value="${s.id}">${s.name} (${s.class_name})</option>`;
            });
            document.getElementById("predictions-dashboard").style.display = "none";
        } catch (err) {
            showToast("Failed to load student selectors", "error");
        }
    } else {
        // Directly load self predictions
        if (state.user.linked_student_id) {
            loadStudentPredictionDashboard(state.user.linked_student_id);
        } else {
            showToast("Your account has no student linked profile.", "error");
        }
    }
}

async function loadStudentPredictionDashboard(studentId) {
    if (!studentId) {
        document.getElementById("predictions-dashboard").style.display = "none";
        return;
    }
    
    try {
        const pred = await apiFetch(`/predictions/student/${studentId}`);
        state.predictionDetails = pred;
        
        // Populate overall widgets
        document.getElementById("student-cluster-display").innerText = pred.learning_cluster;
        document.getElementById("student-predicted-grade-display").innerText = `${pred.predicted_grade.toFixed(1)}%`;
        
        // Update Risk Gauge (Circular Dial)
        updateRiskGauge(pred.risk_score, pred.risk_level);
        
        // Update Recommendations
        const recList = document.getElementById("recommendations-list");
        recList.innerHTML = "";
        pred.recommendations.forEach(r => {
            const isCritical = r.includes("CRITICAL:") || r.includes("INTERVENTION");
            const isWarning = r.includes("WARNING:") || r.includes("ALERT:");
            let borderStyle = 'style="border-left-color: var(--success); background: rgba(16,185,129,0.03);"';
            
            if (isCritical) {
                borderStyle = 'style="border-left-color: var(--danger); background: rgba(239,68,68,0.05);"';
            } else if (isWarning) {
                borderStyle = 'style="border-left-color: var(--warning); background: rgba(245,158,11,0.05);"';
            }
            
            recList.innerHTML += `<p ${borderStyle}>${r}</p>`;
        });

        // Set up subject tabs for SHAP XAI plot
        setupExplanationTabs(pred.explanations);

        document.getElementById("predictions-dashboard").style.display = "block";
    } catch (err) {
        showToast(err.message, "error");
        document.getElementById("predictions-dashboard").style.display = "none";
    }
}

function updateRiskGauge(score, level) {
    const valueText = document.getElementById("risk-score-value");
    const badge = document.getElementById("risk-level-badge");
    const fill = document.getElementById("risk-gauge-fill");

    valueText.innerText = `${score.toFixed(1)}%`;
    badge.className = `risk-badge ${level.toLowerCase()}`;
    badge.innerText = level;

    // Fill style: Conic gradient representation on gauge border circle
    let activeColor = "var(--success)";
    if (level === "Medium") activeColor = "var(--warning)";
    if (level === "High") activeColor = "var(--danger)";

    fill.style.background = `conic-gradient(${activeColor} ${score * 3.6}deg, transparent 0deg)`;
}

function setupExplanationTabs(explanations) {
    const row = document.getElementById("explanations-tabs");
    row.innerHTML = "";
    
    if (explanations.length === 0) {
        row.innerHTML = '<span class="text-secondary">No analytical explanations logged.</span>';
        return;
    }

    explanations.forEach((expl, index) => {
        const activeClass = index === 0 ? "active" : "";
        row.innerHTML += `<button class="tab-btn ${activeClass}" onclick="switchExplanationTab(${expl.subject_id})">${expl.subject_name}</button>`;
    });

    // Default to show first
    switchExplanationTab(explanations[0].subject_id);
}

function switchExplanationTab(subjectId) {
    state.activeExplanationSubjId = subjectId;
    
    // Toggle active state on tab buttons
    document.querySelectorAll("#explanations-tabs .tab-btn").forEach(btn => {
        const onClickStr = btn.getAttribute("onclick");
        if (onClickStr.includes(`(${subjectId})`)) {
            btn.classList.add("active");
        } else {
            btn.classList.remove("active");
        }
    });

    const expl = state.predictionDetails.explanations.find(e => e.subject_id === subjectId);
    if (!expl) return;

    // Set SHAP Image
    const imgEl = document.getElementById("shap-image-element");
    imgEl.src = expl.chart_image;

    // Set Factors list breakdown details
    const listEl = document.getElementById("shap-details-list");
    listEl.innerHTML = "";
    
    expl.contributions.forEach(c => {
        const isUp = c.impact >= 0;
        const trendClass = isUp ? "up" : "down";
        const prefix = isUp ? "+" : "";
        const indicator = isUp ? '<i class="fa-solid fa-caret-up"></i>' : '<i class="fa-solid fa-caret-down"></i>';

        listEl.innerHTML += `
            <li>
                <span>${c.feature} (${c.value.toFixed(1)}${c.feature.includes("Rate") || c.feature.includes("Trend") ? "%" : ""})</span>
                <span class="val ${trendClass}">${indicator} ${prefix}${c.impact.toFixed(1)}%</span>
            </li>
        `;
    });
}

// --- MODEL REGISTRY ---
async function loadRegistryData() {
    try {
        const registry = await apiFetch("/models");
        renderRegistryList(registry);
    } catch (err) {
        showToast("Error retrieving registry logs", "error");
    }
}

function renderRegistryList(models) {
    const list = document.getElementById("registry-list");
    list.innerHTML = "";

    if (models.length === 0) {
        list.innerHTML = '<div class="card glass" style="grid-column: 1/-1; text-align: center;"><p class="text-secondary">No models trained yet.</p></div>';
        return;
    }

    // Group models by type to show comparisons
    const types = {
        grade: { title: "Grade Prediction (Regression)", icon: "fa-graduation-cap" },
        pass_fail: { title: "Pass/Fail Classification (Binary)", icon: "fa-circle-check" },
        clustering: { title: "Behavior Clustering (K-Means)", icon: "fa-users" }
    };

    // Keep unique active models or recent histories
    const modelsByType = {};
    models.forEach(m => {
        if (!modelsByType[m.model_type]) modelsByType[m.model_type] = [];
        modelsByType[m.model_type].push(m);
    });

    Object.keys(types).forEach(type => {
        const instances = modelsByType[type] || [];
        const activeModel = instances.find(m => m.is_active);
        
        let activeHTML = '<p class="text-muted">No active model loaded. Retrain models to construct one.</p>';
        let historyHTML = '';

        if (activeModel) {
            const dateStr = new Date(activeModel.trained_on).toLocaleString();
            let metricName = "Accuracy";
            let metricValue = "N/A";
            
            if (type === "grade") {
                metricName = "RMSE Accuracy";
                metricValue = activeModel.metrics.best_rmse ? activeModel.metrics.best_rmse.toFixed(3) : "N/A";
            } else if (type === "pass_fail") {
                metricName = "F1 Core Score";
                metricValue = activeModel.metrics.best_f1 ? activeModel.metrics.best_f1.toFixed(3) : "N/A";
            } else if (type === "clustering") {
                metricName = "Silhouette Coefficient";
                metricValue = activeModel.metrics.silhouette_score ? activeModel.metrics.silhouette_score.toFixed(3) : "N/A";
            }

            activeHTML = `
                <div class="status-indicator"><i class="fa-solid fa-circle-check"></i> Active serving</div>
                <div class="model-meta" style="margin-top: 8px;">Algorithm: <strong>${activeModel.algorithm}</strong></div>
                <div class="model-meta">Registered: ${dateStr}</div>
                <div class="model-metrics-box">
                    <span>Active Metric: ${metricName}</span>
                    <strong>${metricValue}</strong>
                </div>
            `;
        }

        if (instances.length > 0) {
            historyHTML = `
                <table class="model-history-table">
                    <thead>
                        <tr>
                            <th>Algorithm</th>
                            <th>Accuracy</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
            `;
            
            instances.slice(0, 3).forEach(inst => {
                let accVal = "N/A";
                if (type === "grade") accVal = inst.metrics.best_rmse ? `RMSE: ${inst.metrics.best_rmse.toFixed(2)}` : "N/A";
                else if (type === "pass_fail") accVal = inst.metrics.best_f1 ? `F1: ${inst.metrics.best_f1.toFixed(2)}` : "N/A";
                else if (type === "clustering") accVal = inst.metrics.silhouette_score ? `Sil: ${inst.metrics.silhouette_score.toFixed(2)}` : "N/A";

                historyHTML += `
                    <tr>
                        <td>${inst.algorithm}</td>
                        <td>${accVal}</td>
                        <td><span style="color: ${inst.is_active ? 'var(--success)' : 'var(--text-muted)'}">${inst.is_active ? 'Active' : 'Archived'}</span></td>
                    </tr>
                `;
            });
            historyHTML += `</tbody></table>`;
        }

        list.innerHTML += `
            <div class="card glass registry-card">
                <div class="kpi-icon teal" style="margin-bottom: 12px;"><i class="fa-solid ${types[type].icon}"></i></div>
                <h4>${types[type].title}</h4>
                ${activeHTML}
                <h5 style="font-size: 12px; font-weight:600; margin-bottom: 6px;">Evaluation Log</h5>
                ${historyHTML}
            </div>
        `;
    });
}

async function retrainPipelineModels() {
    const btn = document.getElementById("retrain-models-btn");
    const originalText = btn.innerHTML;
    
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Running retraining...';
    showToast("Commencing model training. This will re-engineer features...", "info");

    try {
        const res = await apiFetch("/models/retrain", { method: "POST" });
        showToast("Model retraining pipeline complete!", "success");
        loadRegistryData();
    } catch (err) {
        showToast("Error executing training pipeline: " + err.message, "error");
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

// --- REPORTS ---
async function loadReportsData() {
    // Populate report student selection lists
    try {
        const isTeacherAdmin = state.user.role === "admin" || state.user.role === "teacher";
        
        // Student select report list
        const sSelect = document.getElementById("report-student-select");
        sSelect.innerHTML = "";
        
        if (isTeacherAdmin) {
            const list = await apiFetch("/students");
            list.forEach(s => {
                sSelect.innerHTML += `<option value="${s.id}">${s.name} (${s.class_name})</option>`;
            });
        } else {
            // Limited to self
            sSelect.innerHTML = `<option value="${state.user.linked_student_id}">${state.user.username}</option>`;
        }

        // Class select report list (teacher/admin only)
        const cSelect = document.getElementById("report-class-select");
        if (cSelect) {
            cSelect.innerHTML = "";
            state.classes.forEach(c => {
                cSelect.innerHTML += `<option value="${c.id}">${c.class_name}</option>`;
            });
        }
    } catch (err) {
        showToast("Failed to load reports dropdown selectors", "error");
    }
}

async function downloadStudentPDFReport() {
    const studentId = document.getElementById("report-student-select").value;
    if (!studentId) return;

    showToast("Generating PDF report card...", "info");
    
    try {
        const response = await apiFetch(`/reports/student/${studentId}/pdf`);
        const blob = await response.blob();
        
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.style.display = "none";
        a.href = url;
        a.download = `academic_report_student_${studentId}.pdf`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        showToast("PDF report successfully downloaded.", "success");
    } catch (err) {
        showToast("Failed to download PDF report.", "error");
    }
}

async function downloadClassCSVReport() {
    const classId = document.getElementById("report-class-select").value;
    if (!classId) return;

    showToast("Generating class summary CSV sheet...", "info");
    
    try {
        const response = await apiFetch(`/reports/class/${classId}/csv`);
        const blob = await response.blob();
        
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.style.display = "none";
        a.href = url;
        a.download = `class_summary_section_${classId}.csv`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        showToast("CSV sheet successfully downloaded.", "success");
    } catch (err) {
        showToast("Failed to download CSV sheet.", "error");
    }
}

// 7. Events Listeners Setup
function setupEventListeners() {
    // 1. Sidebar Nav
    document.querySelectorAll(".sidebar-nav li").forEach(li => {
        li.addEventListener("click", (e) => {
            e.preventDefault();
            const viewName = li.getAttribute("data-view");
            switchView(viewName);
        });
    });

    // 2. Login Form
    document.getElementById("login-form").addEventListener("submit", handleLoginSubmit);
    
    // 3. Logout Button
    document.getElementById("logout-btn").addEventListener("click", handleLogout);

    // 4. Students search and filter change
    document.getElementById("students-search").addEventListener("input", loadStudentsData);
    document.getElementById("students-class-filter").addEventListener("change", loadStudentsData);
    
    // 5. Add student modal buttons
    document.getElementById("add-student-btn").addEventListener("click", openAddStudent);
    document.querySelectorAll(".btn-close-modal").forEach(btn => {
        btn.addEventListener("click", () => {
            document.getElementById("student-modal").style.display = "none";
        });
    });
    
    document.getElementById("student-form").addEventListener("submit", saveStudent);

    // 6. Attendance sheets triggers
    const loadAttBtn = document.getElementById("load-attendance-btn");
    if (loadAttBtn) loadAttBtn.addEventListener("click", loadAttendanceSheet);
    
    const saveAttBtn = document.getElementById("save-attendance-btn");
    if (saveAttBtn) saveAttBtn.addEventListener("click", saveAttendanceSheet);

    // 7. Marks sheets triggers
    const loadMarksBtn = document.getElementById("load-marks-btn");
    if (loadMarksBtn) loadMarksBtn.addEventListener("click", loadMarksList);
    
    const saveMarksBtn = document.getElementById("save-marks-btn");
    if (saveMarksBtn) saveMarksBtn.addEventListener("click", saveMarksSheet);

    // 8. Predictions selector
    const predSelect = document.getElementById("predictions-student-select");
    if (predSelect) {
        predSelect.addEventListener("change", (e) => {
            loadStudentPredictionDashboard(e.target.value);
        });
    }

    // 9. Model retrain trigger
    const retrainBtn = document.getElementById("retrain-models-btn");
    if (retrainBtn) retrainBtn.addEventListener("click", retrainPipelineModels);

    // 10. Reports downloads
    document.getElementById("download-pdf-report-btn").addEventListener("click", downloadStudentPDFReport);
    
    const csvBtn = document.getElementById("download-csv-report-btn");
    if (csvBtn) csvBtn.addEventListener("click", downloadClassCSVReport);
}

// 8. Auth submits
async function handleLoginSubmit(e) {
    e.preventDefault();
    const usernameInput = document.getElementById("login-username").value;
    const passwordInput = document.getElementById("login-password").value;
    const loginBtn = document.getElementById("login-btn");
    
    loginBtn.disabled = true;
    loginBtn.innerText = "Signing in...";

    const formData = new FormData();
    formData.append("username", usernameInput);
    formData.append("password", passwordInput);

    try {
        const response = await fetch(`${API_BASE}/auth/login`, {
            method: "POST",
            body: formData
        });

        if (!response.ok) {
            throw new Error("Invalid username or password");
        }

        const data = await response.json();
        
        state.token = data.access_token;
        localStorage.setItem("token", data.access_token);
        
        await fetchCurrentUser();
        showApp();
        showToast(`Welcome back, ${state.user.username}!`, "success");
    } catch (err) {
        showToast(err.message, "error");
    } finally {
        loginBtn.disabled = false;
        loginBtn.innerHTML = '<span>Sign In</span> <i class="fa-solid fa-arrow-right"></i>';
    }
}

function handleLogout() {
    state.token = null;
    state.user = null;
    localStorage.removeItem("token");
    
    // Clear ApexCharts references
    if (state.charts.gradesDist) { state.charts.gradesDist.destroy(); state.charts.gradesDist = null; }
    if (state.charts.correlation) { state.charts.correlation.destroy(); state.charts.correlation = null; }
    
    showLogin();
}

// 9. Toast System Alert Helper
function showToast(message, type = "info") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;

    let icon = '<i class="fa-solid fa-info-circle toast-icon"></i>';
    if (type === "success") icon = '<i class="fa-solid fa-circle-check toast-icon"></i>';
    if (type === "error") icon = '<i class="fa-solid fa-triangle-exclamation toast-icon"></i>';

    toast.innerHTML = `
        ${icon}
        <span class="toast-message">${message}</span>
    `;

    container.appendChild(toast);

    // Auto dismiss after 4s
    setTimeout(() => {
        toast.style.animation = "toastSlideIn 0.3s cubic-bezier(0.16, 1, 0.3, 1) reverse forwards";
        setTimeout(() => {
            toast.remove();
        }, 300);
    }, 4000);
}
