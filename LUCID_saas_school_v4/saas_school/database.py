"""
Full SaaS multi-tenant database schema.
All tables are scoped to school_id for complete data isolation.
"""
import sqlite3, os, hashlib, secrets
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'saas_school.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db(); c = conn.cursor()
    c.executescript("""
    -- ── PLATFORM LEVEL ──────────────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS platform_admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TEXT DEFAULT (datetime('now'))
    );

    -- Platform-wide settings (pricing, payment details, etc.)
    CREATE TABLE IF NOT EXISTS platform_settings (
        key   TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );

    -- Subscription payment submissions from schools
    CREATE TABLE IF NOT EXISTS subscription_payments (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id       INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
        plan            TEXT NOT NULL DEFAULT 'basic',
        period_type     TEXT NOT NULL DEFAULT 'termly'
                            CHECK(period_type IN ('termly','annual')),
        amount_paid     REAL NOT NULL DEFAULT 0,
        payment_method  TEXT NOT NULL DEFAULT 'momo_mtn',
        reference       TEXT NOT NULL DEFAULT '',
        academic_year   TEXT NOT NULL DEFAULT '',
        term            INTEGER DEFAULT NULL,
        notes           TEXT DEFAULT '',
        status          TEXT NOT NULL DEFAULT 'pending'
                            CHECK(status IN ('pending','approved','rejected')),
        submitted_at    TEXT DEFAULT (datetime('now')),
        reviewed_at     TEXT DEFAULT '',
        reviewed_by     TEXT DEFAULT '',
        rejection_reason TEXT DEFAULT '',
        extends_to      TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS schools (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        short_name TEXT NOT NULL UNIQUE,
        address TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        email TEXT DEFAULT '',
        motto TEXT DEFAULT 'Excellence in Education',
        logo_path TEXT DEFAULT '',
        primary_color TEXT DEFAULT '#1B4332',
        secondary_color TEXT DEFAULT '#D4A017',
        subscription_plan TEXT DEFAULT 'basic' CHECK(subscription_plan IN ('basic','standard','premium')),
        subscription_status TEXT DEFAULT 'active' CHECK(subscription_status IN ('active','expired','suspended')),
        subscription_expires TEXT DEFAULT '',
        max_students INTEGER DEFAULT 500,
        current_term INTEGER DEFAULT 1,
        current_year TEXT DEFAULT '2025/2026',
        created_at TEXT DEFAULT (datetime('now'))
    );

    -- ── SCHOOL LEVEL ─────────────────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        username TEXT NOT NULL,
        email TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'teacher' CHECK(role IN ('school_admin','teacher')),
        full_name TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        is_active INTEGER DEFAULT 1,
        last_login TEXT DEFAULT '',
        created_at TEXT DEFAULT (datetime('now')),
        UNIQUE(school_id, username)
    );

    CREATE TABLE IF NOT EXISTS classes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        level TEXT DEFAULT 'JHS',
        capacity INTEGER DEFAULT 40,
        class_teacher_id INTEGER REFERENCES users(id),
        created_at TEXT DEFAULT (datetime('now')),
        UNIQUE(school_id, name)
    );

    CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        code TEXT NOT NULL,
        is_core INTEGER DEFAULT 1,
        UNIQUE(school_id, code)
    );

    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        student_id TEXT NOT NULL,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        date_of_birth TEXT DEFAULT '',
        gender TEXT DEFAULT '',
        class_id INTEGER REFERENCES classes(id),
        photo_path TEXT DEFAULT '',
        parent_name TEXT DEFAULT '',
        parent_phone TEXT DEFAULT '',
        parent_email TEXT DEFAULT '',
        parent_whatsapp TEXT DEFAULT '',
        address TEXT DEFAULT '',
        fee_amount REAL DEFAULT 0,
        fee_paid REAL DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now')),
        UNIQUE(school_id, student_id)
    );

    CREATE TABLE IF NOT EXISTS scores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
        subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
        term INTEGER NOT NULL,
        academic_year TEXT NOT NULL,
        class_score REAL DEFAULT 0,
        exam_score REAL DEFAULT 0,
        total REAL GENERATED ALWAYS AS (ROUND(class_score + exam_score, 1)) STORED,
        entered_by INTEGER REFERENCES users(id),
        UNIQUE(school_id, student_id, subject_id, term, academic_year)
    );

    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
        term INTEGER NOT NULL,
        academic_year TEXT NOT NULL,
        days_present INTEGER DEFAULT 0,
        days_absent INTEGER DEFAULT 0,
        total_days INTEGER DEFAULT 0,
        UNIQUE(school_id, student_id, term, academic_year)
    );

    CREATE TABLE IF NOT EXISTS remarks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
        term INTEGER NOT NULL,
        academic_year TEXT NOT NULL,
        conduct TEXT DEFAULT 'Good',
        class_teacher_remark TEXT DEFAULT '',
        head_teacher_remark TEXT DEFAULT '',
        interest TEXT DEFAULT '',
        next_term_begins TEXT DEFAULT '',
        UNIQUE(school_id, student_id, term, academic_year)
    );

    CREATE TABLE IF NOT EXISTS fees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
        term INTEGER NOT NULL,
        academic_year TEXT NOT NULL,
        fee_type TEXT DEFAULT 'School Fees',
        amount_due REAL DEFAULT 0,
        amount_paid REAL DEFAULT 0,
        payment_date TEXT DEFAULT '',
        payment_method TEXT DEFAULT '',
        notes TEXT DEFAULT '',
        recorded_by INTEGER REFERENCES users(id),
        created_at TEXT DEFAULT (datetime('now')),
        UNIQUE(school_id, student_id, fee_type, term, academic_year)
    );

    CREATE TABLE IF NOT EXISTS timetable (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) ON DELETE CASCADE,
        class_id INTEGER REFERENCES classes(id) ON DELETE CASCADE,
        subject_id INTEGER REFERENCES subjects(id),
        teacher_id INTEGER REFERENCES users(id),
        day_of_week TEXT NOT NULL CHECK(day_of_week IN ('Monday','Tuesday','Wednesday','Thursday','Friday')),
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        room TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS email_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id),
        student_id INTEGER REFERENCES students(id),
        parent_email TEXT DEFAULT '',
        term INTEGER,
        academic_year TEXT DEFAULT '',
        channel TEXT DEFAULT 'email' CHECK(channel IN ('email','sms')),
        status TEXT DEFAULT 'pending' CHECK(status IN ('sent','failed','pending')),
        sent_at TEXT DEFAULT (datetime('now')),
        error_message TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS sms_config (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER REFERENCES schools(id) UNIQUE,
        provider TEXT DEFAULT 'hubtel',
        api_key TEXT DEFAULT '',
        api_secret TEXT DEFAULT '',
        sender_id TEXT DEFAULT 'SCHOOL',
        is_active INTEGER DEFAULT 0
    );
    """)

    c.execute("""CREATE TABLE IF NOT EXISTS grading_scales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        school_id INTEGER NOT NULL UNIQUE,
        grades_json TEXT NOT NULL,
        aggregate_subjects TEXT DEFAULT 'best6',
        agg_distinction INTEGER DEFAULT 12,
        agg_credit       INTEGER DEFAULT 18,
        agg_pass         INTEGER DEFAULT 24,
        class_score_max  INTEGER DEFAULT 40,
        exam_score_max   INTEGER DEFAULT 60,
        FOREIGN KEY(school_id) REFERENCES schools(id)
    )""")

    # ── Seed platform admin ───────────────────────────────────────────────────
    c.execute("SELECT COUNT(*) FROM platform_admins")
    if c.fetchone()[0] == 0:
        ph = hashlib.sha256("admin123".encode()).hexdigest()
        c.execute("""INSERT INTO platform_admins (username,email,password_hash)
                     VALUES (?,?,?)""", ('superadmin','admin@lucidiThub.com', ph))

    # ── Seed platform settings (pricing + payment details) ────────────────────
    default_settings = {
        # Pricing by plan (GH₵ per term)
        'price_basic_termly':    '150',
        'price_standard_termly': '250',
        'price_premium_termly':  '400',
        # Annual price (covers 3 terms — discounted)
        'price_basic_annual':    '400',
        'price_standard_annual': '650',
        'price_premium_annual':  '1050',
        # Plan limits
        'limit_basic_students':    '200',
        'limit_standard_students': '500',
        'limit_premium_students':  '2000',
        # Mobile Money details
        'momo_mtn_number':      '0542361753',
        'momo_mtn_name':        'Lucid IT Hub',
        'momo_vodafone_number': '',
        'momo_vodafone_name':   '',
        'momo_at_number':       '',
        'momo_at_name':         '',
        # Bank details
        'bank_name':            'GCB Bank Ghana',
        'bank_account_name':    'Lucid IT Hub Ltd',
        'bank_account_number':  '1234567890',
        'bank_branch':          'Accra Main Branch',
        'bank_swift':           'GHCBGHAC',
        # Trial / grace period (days after expiry before suspension)
        'grace_period_days':    '7',
        # Owner contact
        'support_whatsapp':     '0542361753',
        'support_email':        'support@lucidiThub.com',
    }
    for key, value in default_settings.items():
        c.execute("INSERT OR IGNORE INTO platform_settings (key,value) VALUES (?,?)", (key, value))

    # ── Seed demo school ──────────────────────────────────────────────────────
    c.execute("SELECT COUNT(*) FROM schools")
    if c.fetchone()[0] == 0:
        c.execute("""INSERT INTO schools
            (name,short_name,address,phone,email,motto,primary_color,
             secondary_color,subscription_plan,current_term,current_year)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            ('Lucid International School','LIS',
             'P.O. Box 123, Accra, Ghana','0542361753',
             'info@lucidschool.edu.gh','Excellence in Education',
             '#1B4332','#D4A017','premium',1,'2025/2026'))

        school_id = c.lastrowid

        # School admin user
        ph = hashlib.sha256("school123".encode()).hexdigest()
        c.execute("""INSERT INTO users
            (school_id,username,email,password_hash,role,full_name)
            VALUES (?,?,?,?,?,?)""",
            (school_id,'schooladmin','admin@lucidschool.edu.gh',
             ph,'school_admin','School Administrator'))

        admin_id = c.lastrowid

        # Classes
        class_names = [
            ('Basic 7A','JHS',35),('Basic 7B','JHS',35),
            ('Basic 8A','JHS',35),('Basic 8B','JHS',35),
            ('Basic 9A','JHS',35),('Basic 9B','JHS',35),
        ]
        class_ids = []
        for cn, lvl, cap in class_names:
            c.execute("""INSERT INTO classes (school_id,name,level,capacity,class_teacher_id)
                         VALUES (?,?,?,?,?)""", (school_id,cn,lvl,cap,admin_id))
            class_ids.append(c.lastrowid)

        # Subjects
        subjects = [
            ('Mathematics','MATH',1),('English Language','ENG',1),
            ('Integrated Science','SCI',1),('Social Studies','SOC',1),
            ('Religious & Moral Education','RME',1),
            ('Ghanaian Language (TWI)','TWI',1),
            ('Creative Arts','CA',0),('Information Technology','IT',0),
            ('Career Technology','CT',0),
        ]
        subj_ids = []
        for sn, sc, ic in subjects:
            c.execute("""INSERT INTO subjects (school_id,name,code,is_core)
                         VALUES (?,?,?,?)""", (school_id,sn,sc,ic))
            subj_ids.append(c.lastrowid)

        # Sample students (Basic 9A = class_ids[4])
        basic9a = class_ids[4]
        students_data = [
            ('STU001','Adjei','Damoah Sebastian','2010-03-15','Male',
             'Mr. Daniel Adjei','0244123456','daniel.adjei@gmail.com','0244123456'),
            ('STU002','Amisare','Sarkodie Jake','2010-07-22','Male',
             'Mrs. Grace Sarkodie','0244234567','grace.sarkodie@yahoo.com','0244234567'),
            ('STU003','Appiah','Kyere Noble','2009-11-08','Male',
             'Mr. Joseph Appiah','0244345678','joseph.appiah@gmail.com','0244345678'),
            ('STU004','Jones','Tommy Smart','2010-01-30','Male',
             'Mrs. Cecilia Jones','0244456789','cecilia.jones@hotmail.com','0244456789'),
            ('STU005','Gbarah','Ivan Dziedzorm','2010-05-14','Male',
             'Mr. Victor Gbarah','0244567890','victor.gbarah@gmail.com','0244567890'),
            ('STU006','Adomako','Leanne Pokuaa','2010-09-25','Female',
             'Mrs. Esi Adomako','0244678901','esi.adomako@gmail.com','0244678901'),
            ('STU007','Adomako','Lillian Pokuaa','2010-09-25','Female',
             'Mrs. Esi Adomako','0244678901','esi.adomako@gmail.com','0244678901'),
            ('STU008','Asiedu','Nhyira Mary','2010-02-18','Female',
             'Mr. Frank Asiedu','0244789012','frank.asiedu@gmail.com','0244789012'),
            ('STU009','Fomwaa','Christabel','2010-06-03','Female',
             'Mrs. Patience Fomwaa','0244890123','patience.fomwaa@yahoo.com','0244890123'),
            ('STU010','Owusuaa','Lordina Siwas','2009-12-20','Female',
             'Mr. Bright Owusu','0244901234','bright.owusu@gmail.com','0244901234'),
            ('STU011','Mahama','Inaaya','2010-04-11','Female',
             'Mr. Abdul Mahama','0245012345','abdul.mahama@gmail.com','0245012345'),
            ('STU012','Precious','Yawson Amenueve','2010-08-07','Female',
             'Mrs. Dora Yawson','0245123456','dora.yawson@hotmail.com','0245123456'),
        ]
        stu_ids = []
        for sd in students_data:
            c.execute("""INSERT INTO students
                (school_id,student_id,last_name,first_name,date_of_birth,gender,
                 class_id,parent_name,parent_phone,parent_email,parent_whatsapp,
                 fee_amount,fee_paid)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (school_id,sd[0],sd[1],sd[2],sd[3],sd[4],
                 basic9a,sd[5],sd[6],sd[7],sd[8],500.00,500.00))
            stu_ids.append(c.lastrowid)

        # Scores
        import random; random.seed(42)
        scores_raw = {
            0:[69,79,83,87,88,67,54,73,67], 1:[56,65,71,83,96,43,66,52,73],
            2:[84,79,71,89,92,79,75,47,73], 3:[54,57,56,77,88,37,78,37,53],
            4:[58,55,76,72,85,47,74,42,75], 5:[49,52,58,74,76,47,53,38,54],
            6:[57,58,73,77,80,51,61,33,63], 7:[53,77,69,85,90,59,64,36,72],
            8:[61,63,71,86,85,68,56,56,40], 9:[70,62,81,83,83,69,64,42,67],
            10:[58,60,59,83,82,63,70,43,60],11:[69,62,72,89,82,37,70,31,68],
        }
        conducts = ['Excellent','Very Good','Good','Good','Very Good','Good',
                    'Very Good','Excellent','Good','Very Good','Good','Excellent']
        teacher_remarks = [
            'A dedicated student who consistently performs above average.',
            'Shows great potential. Needs to focus more on TWI.',
            'Excellent student. Maintains top position in most subjects.',
            'Good student. Extra attention to Maths will yield better results.',
            'Outstanding performance. Shows leadership qualities.',
            'Average performance. More effort needed in Computing.',
            'Good progress this term. Keep it up.',
            'Hardworking student with excellent manners.',
            'Shows resilience despite challenges. Keep pushing.',
            'Brilliant student. Science performance is commendable.',
            'Consistent performer. Can do better with more practice.',
            'Very good student. Works hard and is well-mannered.',
        ]
        head_remarks = [
            'Keep up the excellent work.','Promoted to next class with distinction.',
            'Outstanding. Maintain this standard.','Good effort. More dedication needed.',
            'Excellent work. A model student.','Satisfactory. More effort required.',
            'Good performance. Stay focused.','Excellent. You are a pride to this school.',
            'Good. Consistency is key.','Very good. Maintain this standard.',
            'Good. Strive for excellence.','Very good. Keep it up.',
        ]
        for i, (stu_id, sc_list) in enumerate(zip(stu_ids, scores_raw.values())):
            for subj_id, total in zip(subj_ids, sc_list):
                cs = round(total * 0.4, 1); es = round(total * 0.6, 1)
                c.execute("""INSERT OR IGNORE INTO scores
                    (school_id,student_id,subject_id,term,academic_year,class_score,exam_score,entered_by)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (school_id,stu_id,subj_id,1,'2025/2026',cs,es,admin_id))
            total_days=66; absent=random.randint(0,5); present=total_days-absent
            c.execute("""INSERT OR IGNORE INTO attendance
                (school_id,student_id,term,academic_year,days_present,days_absent,total_days)
                VALUES (?,?,?,?,?,?,?)""",
                (school_id,stu_id,1,'2025/2026',present,absent,total_days))
            c.execute("""INSERT OR IGNORE INTO remarks
                (school_id,student_id,term,academic_year,conduct,
                 class_teacher_remark,head_teacher_remark,interest,next_term_begins)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (school_id,stu_id,1,'2025/2026',conducts[i],
                 teacher_remarks[i],head_remarks[i],'Academic',
                 'Monday, 14th April 2026'))
            c.execute("""INSERT OR IGNORE INTO fees
                (school_id,student_id,term,academic_year,fee_type,amount_due,amount_paid)
                VALUES (?,?,?,?,?,?,?)""",
                (school_id,stu_id,1,'2025/2026','School Fees',500.00,500.00))

        # Timetable sample
        days = ['Monday','Tuesday','Wednesday','Thursday','Friday']
        times = [('07:30','08:15'),('08:15','09:00'),('09:00','09:45'),
                 ('10:00','10:45'),('10:45','11:30'),('11:30','12:15')]
        for di, day in enumerate(days):
            for ti, (st, et) in enumerate(times[:len(subj_ids)]):
                sidx = (di * len(times) + ti) % len(subj_ids)
                c.execute("""INSERT OR IGNORE INTO timetable
                    (school_id,class_id,subject_id,teacher_id,day_of_week,start_time,end_time)
                    VALUES (?,?,?,?,?,?,?)""",
                    (school_id,basic9a,subj_ids[sidx],admin_id,day,st,et))

    conn.commit(); conn.close()
    print("✅ SaaS database initialised.")

def hash_password(pw): return hashlib.sha256(pw.encode()).hexdigest()
def check_password(pw, h): return hashlib.sha256(pw.encode()).hexdigest() == h

if __name__ == '__main__': init_db()
