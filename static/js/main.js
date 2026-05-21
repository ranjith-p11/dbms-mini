document.addEventListener('DOMContentLoaded', () => {
    // Navigation
    const navItems = document.querySelectorAll('.nav-item');
    const contentSections = document.querySelectorAll('.content-section');

    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            
            // Remove active class from all
            navItems.forEach(nav => nav.classList.remove('active'));
            contentSections.forEach(section => section.classList.remove('active'));
            
            // Add active class to clicked item and target section
            item.classList.add('active');
            const targetId = item.getAttribute('data-target');
            document.getElementById(targetId).classList.add('active');
            
            // If navigating to a specific tab, load its data
            if(targetId === 'dashboard') loadStats();
            if(targetId === 'students') loadStudents();
            if(targetId === 'rooms') loadRooms();
            if(targetId === 'allocations') loadAllocations();
            if(targetId === 'complaints') loadComplaints();
        });
    });

    // Initial data load
    loadStats();
    loadRecentComplaints();

    // Form Submissions
    document.getElementById('addStudentForm').addEventListener('submit', handleAddStudent);
    document.getElementById('addRoomForm').addEventListener('submit', handleAddRoom);
    document.getElementById('addAllocationForm').addEventListener('submit', handleAddAllocation);
    document.getElementById('addComplaintForm').addEventListener('submit', handleAddComplaint);
});

// Modal Logic
function openModal(modalId) {
    document.getElementById(modalId).style.display = 'block';
    
    // Populate select fields when opening certain modals
    if(modalId === 'addAllocationModal') {
        populateStudentsSelect('alloc_student_id');
        populateRoomsSelect('alloc_room_id');
    }
    if(modalId === 'addComplaintModal') {
        populateStudentsSelect('complaint_student_id');
    }
}

function closeModal(modalId) {
    document.getElementById(modalId).style.display = 'none';
}

window.onclick = function(event) {
    if (event.target.classList.contains('modal')) {
        event.target.style.display = 'none';
    }
}

// Data Fetching and Updating DOM

async function loadStats() {
    try {
        const res = await fetch('/api/stats');
        const data = await res.json();
        
        if(data.error) throw new Error(data.error);

        document.getElementById('stat-students').textContent = data.total_students || 0;
        document.getElementById('stat-rooms').textContent = data.total_rooms || 0;
        document.getElementById('stat-occupancy').textContent = (data.occupancy_rate || 0) + '%';
        document.getElementById('stat-complaints').textContent = data.active_complaints || 0;
    } catch(err) {
        console.error("Error loading stats:", err);
    }
}

async function loadRecentComplaints() {
    try {
        const res = await fetch('/api/complaints');
        const data = await res.json();
        
        const tbody = document.querySelector('#recent-complaints-table tbody');
        tbody.innerHTML = '';
        
        let pendingComplaints = data.filter(c => c.status === 'Pending').slice(0, 5); // Just take 5
        
        if(pendingComplaints.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" style="text-align: center;">No recent pending complaints.</td></tr>';
            return;
        }

        pendingComplaints.forEach(complaint => {
            const date = new Date(complaint.date_raised).toLocaleDateString();
            tbody.innerHTML += `
                <tr>
                    <td>${complaint.student_name}</td>
                    <td>${complaint.issue}</td>
                    <td>${date}</td>
                    <td><span class="badge badge-warning">${complaint.status}</span></td>
                </tr>
            `;
        });
    } catch(err) {
        console.error("Error loading recent complaints:", err);
    }
}

async function loadStudents() {
    try {
        const res = await fetch('/api/students');
        const data = await res.json();
        
        const tbody = document.querySelector('#students-table tbody');
        tbody.innerHTML = '';
        
        data.forEach(student => {
            tbody.innerHTML += `
                <tr>
                    <td>${student.student_id}</td>
                    <td>${student.name}</td>
                    <td>${student.department || '-'}</td>
                    <td>${student.year || '-'}</td>
                    <td>${student.phone || '-'}</td>
                    <td>
                        <button class="btn btn-danger" onclick="deleteStudent('${student.student_id}')">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </td>
                </tr>
            `;
        });
    } catch(err) {
        console.error("Error loading students:", err);
    }
}

async function loadRooms() {
    try {
        const res = await fetch('/api/rooms');
        const data = await res.json();
        
        const tbody = document.querySelector('#rooms-table tbody');
        tbody.innerHTML = '';
        
        data.forEach(room => {
            const availability = room.capacity - room.occupied;
            const badgeClass = availability > 0 ? 'badge-success' : 'badge-danger';
            const badgeText = availability > 0 ? 'Available' : 'Full';

            tbody.innerHTML += `
                <tr>
                    <td>${room.room_id}</td>
                    <td><strong>${room.room_number}</strong></td>
                    <td>${room.capacity}</td>
                    <td>${room.occupied}</td>
                    <td><span class="badge ${badgeClass}">${badgeText} (${availability} beds left)</span></td>
                </tr>
            `;
        });
    } catch(err) {
        console.error("Error loading rooms:", err);
    }
}

async function loadAllocations() {
    try {
        const res = await fetch('/api/allocations');
        const data = await res.json();
        
        const tbody = document.querySelector('#allocations-table tbody');
        tbody.innerHTML = '';
        
        data.forEach(alloc => {
            const date = new Date(alloc.date_allocated).toLocaleDateString();
            tbody.innerHTML += `
                <tr>
                    <td>${alloc.alloc_id}</td>
                    <td>${alloc.student_id}</td>
                    <td>${alloc.student_name}</td>
                    <td><span class="badge badge-info">Room ${alloc.room_number}</span></td>
                    <td>${date}</td>
                    <td>
                        <button class="btn btn-danger" onclick="removeAllocation(${alloc.alloc_id}, ${alloc.room_id})">
                            Release
                        </button>
                    </td>
                </tr>
            `;
        });
    } catch(err) {
        console.error("Error loading allocations:", err);
    }
}

async function loadComplaints() {
    try {
        const res = await fetch('/api/complaints');
        const data = await res.json();
        
        const tbody = document.querySelector('#complaints-table tbody');
        tbody.innerHTML = '';
        
        data.forEach(complaint => {
            const date = new Date(complaint.date_raised).toLocaleDateString();
            const badgeClass = complaint.status === 'Resolved' ? 'badge-success' : 'badge-warning';
            
            let actionBtn = complaint.status === 'Pending' ? 
                `<button class="btn btn-success" onclick="resolveComplaint(${complaint.complaint_id})">
                    <i class="fa-solid fa-check"></i> Resolve
                </button>` : `<span style="color:var(--success)"><i class="fa-solid fa-check-double"></i> Done</span>`;

            tbody.innerHTML += `
                <tr>
                    <td>${complaint.complaint_id}</td>
                    <td>${complaint.student_name}</td>
                    <td>${complaint.issue}</td>
                    <td>${date}</td>
                    <td><span class="badge ${badgeClass}">${complaint.status}</span></td>
                    <td>${actionBtn}</td>
                </tr>
            `;
        });
    } catch(err) {
        console.error("Error loading complaints:", err);
    }
}

// Select Populators
async function populateStudentsSelect(selectId) {
    try {
        const res = await fetch('/api/students');
        const data = await res.json();
        const select = document.getElementById(selectId);
        select.innerHTML = '<option value="">Select Student</option>';
        data.forEach(student => {
            select.innerHTML += `<option value="${student.student_id}">${student.name} (${student.student_id})</option>`;
        });
    } catch(err) {
        console.error("Error loading students for select:", err);
    }
}

async function populateRoomsSelect(selectId) {
    try {
        const res = await fetch('/api/rooms');
        const data = await res.json();
        const select = document.getElementById(selectId);
        select.innerHTML = '<option value="">Select Room</option>';
        data.forEach(room => {
            if(room.occupied < room.capacity) {
                select.innerHTML += `<option value="${room.room_id}">Room ${room.room_number} (${room.capacity - room.occupied} left)</option>`;
            }
        });
    } catch(err) {
        console.error("Error loading rooms for select:", err);
    }
}

// Handlers for Add Operations

async function handleAddStudent(e) {
    e.preventDefault();
    const data = {
        student_id: document.getElementById('student_id').value,
        name: document.getElementById('student_name').value,
        department: document.getElementById('student_dept').value,
        year: document.getElementById('student_year').value,
        phone: document.getElementById('student_phone').value
    };
    
    try {
        const res = await fetch('/api/students', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        });
        if(res.ok) {
            closeModal('addStudentModal');
            document.getElementById('addStudentForm').reset();
            loadStudents();
            loadStats();
        } else {
            const err = await res.json();
            alert("Error: " + err.error);
        }
    } catch(error) {
        alert("An error occurred");
    }
}

async function handleAddRoom(e) {
    e.preventDefault();
    const data = {
        room_number: document.getElementById('room_number').value,
        capacity: document.getElementById('room_capacity').value
    };
    
    try {
        const res = await fetch('/api/rooms', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        });
        if(res.ok) {
            closeModal('addRoomModal');
            document.getElementById('addRoomForm').reset();
            loadRooms();
            loadStats();
        } else {
            const err = await res.json();
            alert("Error: " + err.error);
        }
    } catch(error) {
        alert("An error occurred");
    }
}

async function handleAddAllocation(e) {
    e.preventDefault();
    const data = {
        student_id: document.getElementById('alloc_student_id').value,
        room_id: document.getElementById('alloc_room_id').value
    };
    
    try {
        const res = await fetch('/api/allocations', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        });
        if(res.ok) {
            closeModal('addAllocationModal');
            document.getElementById('addAllocationForm').reset();
            loadAllocations();
            loadStats();
        } else {
            const err = await res.json();
            alert("Error: " + err.error);
        }
    } catch(error) {
        alert("An error occurred");
    }
}

async function handleAddComplaint(e) {
    e.preventDefault();
    const data = {
        student_id: document.getElementById('complaint_student_id').value,
        issue: document.getElementById('complaint_issue').value
    };
    
    try {
        const res = await fetch('/api/complaints', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        });
        if(res.ok) {
            closeModal('addComplaintModal');
            document.getElementById('addComplaintForm').reset();
            loadComplaints();
            loadStats();
            loadRecentComplaints();
        } else {
            const err = await res.json();
            alert("Error: " + err.error);
        }
    } catch(error) {
        alert("An error occurred");
    }
}

// Delete / Resolve actions

async function deleteStudent(student_id) {
    if(!confirm("Are you sure you want to delete this student?")) return;
    try {
        const res = await fetch(`/api/students/${student_id}`, { method: 'DELETE' });
        if(res.ok) {
            loadStudents();
            loadStats();
        } else {
            const err = await res.json();
            alert("Error: " + err.error);
        }
    } catch(err) {
        alert("Error occurred");
    }
}

async function removeAllocation(alloc_id, room_id) {
    if(!confirm("Are you sure you want to release this room?")) return;
    
    try {
        const res = await fetch(`/api/allocations/${alloc_id}/${room_id}`, { method: 'DELETE' });
        if(res.ok) {
            loadAllocations();
            loadStats();
            loadRooms();
        } else {
            const err = await res.json();
            alert("Error: " + err.error);
        }
    } catch(err) {
        alert("Error occurred");
    }
}

async function resolveComplaint(complaint_id) {
    try {
        const res = await fetch(`/api/complaints/${complaint_id}/resolve`, { method: 'PUT' });
        if(res.ok) {
            loadComplaints();
            loadStats();
            loadRecentComplaints();
        } else {
            const err = await res.json();
            alert("Error: " + err.error);
        }
    } catch(err) {
        alert("Error occurred");
    }
}
