from flask import Flask, render_template, request, jsonify
from db_config import get_db_connection
import mysql.connector

app = Flask(__name__)

# ─────────────────────────────────────────
# Helper: run a single-query fetch safely
# ─────────────────────────────────────────
def db_fetch(query, params=(), one=False):
    """Execute a SELECT query and return row(s). Returns (data, error)."""
    conn = get_db_connection()
    if not conn:
        return None, "Database connection failed"
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(query, params)
        result = cursor.fetchone() if one else cursor.fetchall()
        return result, None
    except mysql.connector.Error as e:
        return None, str(e)
    finally:
        cursor.close()
        conn.close()


def db_mutate(queries_and_params):
    """
    Execute one or more (query, params) tuples in a single transaction.
    Returns (True, None) on success or (False, error_message) on failure.
    queries_and_params: list of (query_string, params_tuple)
    """
    conn = get_db_connection()
    if not conn:
        return False, "Database connection failed"
    cursor = conn.cursor(dictionary=True)
    try:
        for query, params in queries_and_params:
            cursor.execute(query, params)
        conn.commit()
        return True, None
    except mysql.connector.Error as e:
        conn.rollback()
        return False, str(e)
    except Exception as e:
        conn.rollback()
        return False, f"Unexpected error: {str(e)}"
    finally:
        cursor.close()
        conn.close()


# ─────────────────────────────────────────
# Serve the Frontend
# ─────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')


# ─────────────────────────────────────────
# Dashboard Stats
# (Occupancy derived from allocation table — 3NF compliant)
# ─────────────────────────────────────────
@app.route('/api/stats', methods=['GET'])
def get_stats():
    # Total students
    students_row, err = db_fetch("SELECT COUNT(*) AS cnt FROM students", one=True)
    if err:
        return jsonify({"error": err}), 500

    # Total rooms + capacity
    rooms_row, err = db_fetch(
        "SELECT COUNT(*) AS total_rooms, COALESCE(SUM(capacity), 0) AS total_capacity FROM rooms",
        one=True
    )
    if err:
        return jsonify({"error": err}), 500

    # Total occupied = count of active allocations (normalized — no 'occupied' column)
    occupied_row, err = db_fetch("SELECT COUNT(*) AS cnt FROM allocation", one=True)
    if err:
        return jsonify({"error": err}), 500

    # Pending complaints
    complaints_row, err = db_fetch(
        "SELECT COUNT(*) AS cnt FROM complaints WHERE status = 'Pending'",
        one=True
    )
    if err:
        return jsonify({"error": err}), 500

    total_capacity = rooms_row['total_capacity'] or 0
    total_occupied = occupied_row['cnt'] or 0
    occupancy_rate = round((total_occupied / total_capacity * 100) if total_capacity > 0 else 0, 1)

    return jsonify({
        "total_students": students_row['cnt'],
        "total_rooms": rooms_row['total_rooms'],
        "active_complaints": complaints_row['cnt'],
        "occupancy_rate": occupancy_rate
    })


# ─────────────────────────────────────────
# Students — GET all / POST new
# ─────────────────────────────────────────
@app.route('/api/students', methods=['GET', 'POST'])
def manage_students():
    if request.method == 'GET':
        students, err = db_fetch("SELECT * FROM students ORDER BY name")
        if err:
            return jsonify({"error": err}), 500
        return jsonify(students)

    # POST — Add a new student
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid or missing JSON body"}), 400

    # Validate required fields
    required = ['student_id', 'name']
    for field in required:
        if not data.get(field, '').strip():
            return jsonify({"error": f"Field '{field}' is required"}), 400

    ok, err = db_mutate([(
        """INSERT INTO students (student_id, name, department, year, phone)
           VALUES (%s, %s, %s, %s, %s)""",
        (
            data['student_id'].strip(),
            data['name'].strip(),
            data.get('department', '').strip() or None,
            data.get('year') or None,
            data.get('phone', '').strip() or None
        )
    )])
    if not ok:
        # Duplicate entry gives a user-friendly message
        if 'Duplicate entry' in err:
            return jsonify({"error": f"Student ID '{data['student_id']}' already exists"}), 409
        return jsonify({"error": err}), 400

    return jsonify({"message": "Student added successfully"}), 201


# ─────────────────────────────────────────
# Students — DELETE by student_id
# ─────────────────────────────────────────
@app.route('/api/students/<student_id>', methods=['DELETE'])
def delete_student(student_id):
    # ON DELETE CASCADE handles allocation + complaints cleanup automatically
    ok, err = db_mutate([(
        "DELETE FROM students WHERE student_id = %s",
        (student_id,)
    )])
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"message": "Student deleted successfully"})


# ─────────────────────────────────────────
# Rooms — GET all / POST new
# Occupancy is computed with a subquery (no redundant column)
# ─────────────────────────────────────────
@app.route('/api/rooms', methods=['GET', 'POST'])
def manage_rooms():
    if request.method == 'GET':
        # Derive occupied count from allocation table (3NF — no stored 'occupied')
        rooms, err = db_fetch("""
            SELECT
                r.room_id,
                r.room_number,
                r.capacity,
                COUNT(a.alloc_id) AS occupied
            FROM rooms r
            LEFT JOIN allocation a ON r.room_id = a.room_id
            GROUP BY r.room_id, r.room_number, r.capacity
            ORDER BY r.room_number
        """)
        if err:
            return jsonify({"error": err}), 500
        return jsonify(rooms)

    # POST — Add a new room
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid or missing JSON body"}), 400

    room_number = data.get('room_number', '').strip()
    capacity = data.get('capacity')

    if not room_number:
        return jsonify({"error": "Room number is required"}), 400
    if not capacity or int(capacity) < 1:
        return jsonify({"error": "Capacity must be at least 1"}), 400

    ok, err = db_mutate([(
        "INSERT INTO rooms (room_number, capacity) VALUES (%s, %s)",
        (room_number, int(capacity))
    )])
    if not ok:
        if 'Duplicate entry' in err:
            return jsonify({"error": f"Room '{room_number}' already exists"}), 409
        return jsonify({"error": err}), 400

    return jsonify({"message": "Room added successfully"}), 201


# ─────────────────────────────────────────
# Allocations — GET all / POST new
# ─────────────────────────────────────────
@app.route('/api/allocations', methods=['GET', 'POST'])
def manage_allocations():
    if request.method == 'GET':
        allocations, err = db_fetch("""
            SELECT
                a.alloc_id,
                s.student_id,
                s.name      AS student_name,
                r.room_number,
                r.room_id,
                a.date_allocated
            FROM allocation a
            JOIN students s ON a.student_id = s.student_id
            JOIN rooms    r ON a.room_id    = r.room_id
            ORDER BY a.date_allocated DESC
        """)
        if err:
            return jsonify({"error": err}), 500
        return jsonify(allocations)

    # POST — Allocate a student to a room
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid or missing JSON body"}), 400

    student_id = data.get('student_id', '').strip()
    room_id    = data.get('room_id')

    if not student_id or not room_id:
        return jsonify({"error": "student_id and room_id are required"}), 400

    # Check 1: is the student already allocated?
    existing, err = db_fetch(
        "SELECT alloc_id FROM allocation WHERE student_id = %s",
        (student_id,), one=True
    )
    if err:
        return jsonify({"error": err}), 500
    if existing:
        return jsonify({"error": "Student is already allocated to a room"}), 409

    # Check 2: does the room exist and have space?
    # Use subquery to get real-time occupancy (no stored 'occupied' column)
    room, err = db_fetch("""
        SELECT
            r.capacity,
            COUNT(a.alloc_id) AS occupied
        FROM rooms r
        LEFT JOIN allocation a ON r.room_id = a.room_id
        WHERE r.room_id = %s
        GROUP BY r.room_id, r.capacity
    """, (room_id,), one=True)

    if err:
        return jsonify({"error": err}), 500
    if not room:
        return jsonify({"error": "Room not found"}), 404
    if room['occupied'] >= room['capacity']:
        return jsonify({"error": "Room is at full capacity"}), 400

    # All checks passed — create allocation
    ok, err = db_mutate([(
        "INSERT INTO allocation (student_id, room_id) VALUES (%s, %s)",
        (student_id, int(room_id))
    )])
    if not ok:
        return jsonify({"error": err}), 400

    return jsonify({"message": "Room allocated successfully"}), 201


# ─────────────────────────────────────────
# Allocations — DELETE (release a room)
# ─────────────────────────────────────────
@app.route('/api/allocations/<int:alloc_id>/<int:room_id>', methods=['DELETE'])
def remove_allocation(alloc_id, room_id):
    # Verify the allocation exists
    existing, err = db_fetch(
        "SELECT alloc_id FROM allocation WHERE alloc_id = %s",
        (alloc_id,), one=True
    )
    if err:
        return jsonify({"error": err}), 500
    if not existing:
        return jsonify({"error": "Allocation record not found"}), 404

    ok, err = db_mutate([(
        "DELETE FROM allocation WHERE alloc_id = %s",
        (alloc_id,)
    )])
    if not ok:
        return jsonify({"error": err}), 400

    return jsonify({"message": "Room released successfully"})


# ─────────────────────────────────────────
# Complaints — GET all / POST new
# ─────────────────────────────────────────
@app.route('/api/complaints', methods=['GET', 'POST'])
def manage_complaints():
    if request.method == 'GET':
        complaints, err = db_fetch("""
            SELECT
                c.complaint_id,
                s.name  AS student_name,
                c.student_id,
                c.issue,
                c.status,
                c.date_raised
            FROM complaints c
            JOIN students s ON c.student_id = s.student_id
            ORDER BY c.date_raised DESC
        """)
        if err:
            return jsonify({"error": err}), 500
        # Serialize datetime to string for JSON
        result = []
        for row in complaints:
            row['date_raised'] = str(row['date_raised'])
            result.append(row)
        return jsonify(result)

    # POST — Log a new complaint
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid or missing JSON body"}), 400

    student_id = data.get('student_id', '').strip()
    issue      = data.get('issue', '').strip()

    if not student_id:
        return jsonify({"error": "student_id is required"}), 400
    if not issue:
        return jsonify({"error": "Issue description is required"}), 400

    # Verify student exists
    student, err = db_fetch(
        "SELECT student_id FROM students WHERE student_id = %s",
        (student_id,), one=True
    )
    if err:
        return jsonify({"error": err}), 500
    if not student:
        return jsonify({"error": "Student not found"}), 404

    ok, err = db_mutate([(
        "INSERT INTO complaints (student_id, issue) VALUES (%s, %s)",
        (student_id, issue)
    )])
    if not ok:
        return jsonify({"error": err}), 400

    return jsonify({"message": "Complaint logged successfully"}), 201


# ─────────────────────────────────────────
# Complaints — PUT resolve
# ─────────────────────────────────────────
@app.route('/api/complaints/<int:complaint_id>/resolve', methods=['PUT'])
def resolve_complaint(complaint_id):
    # Verify the complaint exists
    existing, err = db_fetch(
        "SELECT complaint_id FROM complaints WHERE complaint_id = %s",
        (complaint_id,), one=True
    )
    if err:
        return jsonify({"error": err}), 500
    if not existing:
        return jsonify({"error": "Complaint not found"}), 404

    ok, err = db_mutate([(
        "UPDATE complaints SET status = 'Resolved' WHERE complaint_id = %s",
        (complaint_id,)
    )])
    if not ok:
        return jsonify({"error": err}), 400

    return jsonify({"message": "Complaint marked as resolved"})


# ─────────────────────────────────────────
# Run the app
# Change port here if needed (default: 5001)
# ─────────────────────────────────────────
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)
