from flask import Flask, render_template, request, redirect, url_for
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus

app = Flask(__name__)

# Connect database

password = quote_plus("Krubi952!")
conn_str = f"mysql+mysqldb://root:{password}@127.0.0.1:3306/exam_management_program"
engine = create_engine(conn_str, echo=True)

# Home
@app.route('/')
def index():
    with engine.connect() as conn:
        accounts = conn.execute(text("SELECT * FROM accounts")).all()
        tests = conn.execute(text("SELECT * FROM tests")).all()
    return render_template(
        'index.html', accounts=accounts, tests=tests
    )

#Create Account
@app.route('/register', methods=['POST'])
def register():
    with engine.connect() as conn:
        conn.execute(text("INSERT INTO accounts (name, role) " \
            "VALUES (:name, :role)"), request.form)
        conn.commit()
    return redirect(url_for('index'))

#Create Test

@app.route('/create_test', methods = ['POST'])
def create_test():
    test_name = request.form['testName']
    teacher_id = request.form['teacherId']
    questions = request.form['questions'].splitlines()

    with engine.connect() as conn:
        # Insert test
        result = conn.execute(text("""
            INSERT INTO tests (name, teacher_id)
            VALUES (:name, :teacher_id)
        """), {"name": test_name, "teacher_id": teacher_id})
        conn.commit()

         # Get inserted test id
        test_id = result.lastrowid

        # Insert questions
        for q in questions:
            conn.execute(text("""
                INSERT INTO questions (test_id, question_text)
                VALUES (:test_id, :question_text)
            """), {"test_id": test_id, "question_text": q})
        conn.commit()

    return redirect(url_for('index'))

# Start test (display questions)
@app.route('/start_test', methods=['POST'])
def start_test():
    student_id = request.form['studentId']
    test_id = request.form['testId']

    with engine.connect() as conn:
        # Get questions for selected test
        questions = conn.execute(
            text("SELECT * FROM questions WHERE test_id=:test_id"),
            {"test_id": test_id}
        ).all()
        accounts = conn.execute(text("SELECT * FROM accounts")).all()
        tests = conn.execute(text("SELECT * FROM tests")).all()

    return render_template(
        'index.html',
        accounts=accounts,
        tests=tests,
        questions=questions,
        selected_student=student_id,
        selected_test=test_id
    )

# Submit test answers
@app.route('/submit_test', methods=['POST'])
def submit_test():
    student_id = request.form['studentId']
    test_id = request.form['testId']

    with engine.connect() as conn:
        # Check if student already took test
        existing = conn.execute(
            text("SELECT * FROM responses WHERE test_id=:test_id AND student_id=:student_id"),
            {"test_id": test_id, "student_id": student_id}
        ).fetchone()

        if existing:
            return "You have already taken this test!"

        # Insert response
        result = conn.execute(
            text("INSERT INTO responses (test_id, student_id) VALUES (:test_id, :student_id)"),
            {"test_id": test_id, "student_id": student_id}
        )
        conn.commit()

        response_id = result.lastrowid

        # Insert answers
        questions = conn.execute(
            text("SELECT * FROM questions WHERE test_id=:id"),
            {"id": test_id}
        ).all()

        for q in questions:
            answer_text = request.form.get(f'question_{q.id}', '')
            conn.execute(
                text("INSERT INTO answers (response_id, question_id, answer_text) VALUES (:response_id, :question_id, :answer_text)"),
                {"response_id": response_id, "question_id": q.id, "answer_text": answer_text}
            )
        conn.commit()

    return redirect(url_for('index'))

# View responses for grading
@app.route('/view_responses', methods=['POST'])
def view_responses():
    test_id = request.form['testId']
    student_id = request.form['studentId']

    with engine.connect() as conn:
        # Fetch student answers with questions
        responses = conn.execute(text("""
            SELECT q.id as question_id, q.question_text, a.answer_text
            FROM questions q
            LEFT JOIN answers a
            ON q.id = a.question_id
            LEFT JOIN responses r
            ON a.response_id = r.id
            WHERE r.student_id=:student_id AND r.test_id=:test_id
        """), {"student_id": student_id, "test_id": test_id}).all()

        accounts = conn.execute(text("SELECT * FROM accounts")).all()
        tests = conn.execute(text("SELECT * FROM tests")).all()

    return render_template(
        'index.html',
        accounts=accounts,
        tests=tests,
        grading_responses=responses,
        grading_student=student_id,
        grading_test=test_id
    )

#Grade test

@app.route('/grade_test', methods=['POST'])
def grade_test():
    test_id = request.form['testId']
    student_id = request.form['studentId']
    teacher_id = request.form['teacherId']
    marks = request.form['marks']

    with engine.connect() as conn:
        conn.execute(text("""
            UPDATE responses
            SET marks=:marks, graded_by=:teacher_id
            WHERE test_id=:test_id AND student_id=:student_id
        """), {"marks": marks, "teacher_id": teacher_id,
                "test_id": test_id, "student_id": student_id})
        conn.commit()

    return redirect(url_for('index'))

# View grades
@app.route('/view_grades', methods=['POST'])
def view_grades():
    student_id = request.form['studentId']

    with engine.connect() as conn:
        grades = conn.execute(text("""
            SELECT t.name AS test_name, r.marks, a.name AS teacher_name
            FROM responses r
            JOIN tests t ON r.test_id = t.id
            LEFT JOIN accounts a ON r.graded_by = a.id
            WHERE r.student_id = :student_id
        """), {"student_id": student_id}).all()

        student_name = conn.execute(
            text("SELECT name FROM accounts WHERE id=:id"),
            {"id": student_id}).scalar()
        

        accounts = conn.execute(text("SELECT * FROM accounts")).all()
        tests = conn.execute(text("SELECT * FROM tests")).all()

    return render_template(
        'index.html',
        accounts=accounts,
        tests=tests,
        grades=grades,
        grades_student_name=student_name
    )

#Run app
if __name__ == '__main__':
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            print("Connected to database successfully!")
    except Exception as e:
        print("Database connection failed:", e)

    app.run(debug=True)