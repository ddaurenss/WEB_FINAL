-- Check the seeded teaching database. All row changes are rolled back.
\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE
    test_student bigint;
    actual_likes integer;
BEGIN
    IF (SELECT count(*) FROM courses) <> 6
       OR (SELECT count(*) FROM students) <> 3
       OR (SELECT count(*) FROM enrollments) <> 6 THEN
        RAISE EXCEPTION 'Expected 6 courses, 3 students and 6 enrollments';
    END IF;
    IF (SELECT count(*) FROM courses WHERE is_elective) <> 2 THEN
        RAISE EXCEPTION 'Expected 2 elective courses';
    END IF;
    IF (SELECT likes FROM courses WHERE id = 'api-design') IS DISTINCT FROM 11 THEN
        RAISE EXCEPTION 'Expected 11 likes for api-design';
    END IF;
    IF (SELECT count(*) FROM courses c LEFT JOIN enrollments e ON e.course_id = c.id
        WHERE e.id IS NULL) <> 3 THEN
        RAISE EXCEPTION 'Expected 3 courses without enrollments';
    END IF;

    -- Each inner block catches only the expected constraint violation.
    BEGIN
        INSERT INTO students(name, email) VALUES ('Duplicate', 'aigerim@example.com');
        RAISE EXCEPTION 'Unique email constraint is missing';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;
    BEGIN
        UPDATE courses SET credits = 0 WHERE id = 'api-design';
        RAISE EXCEPTION 'Positive credits constraint is missing';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO enrollments(course_id, student_id) VALUES ('modern-frontend', 1);
        RAISE EXCEPTION 'Unique enrollment constraint is missing';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;
    BEGIN
        DELETE FROM courses WHERE id = 'modern-frontend';
        RAISE EXCEPTION 'Course deletion restriction is missing';
    EXCEPTION WHEN foreign_key_violation OR restrict_violation THEN NULL;
    END;

    INSERT INTO students(name, email) VALUES ('Verification Student', 'verify@example.com')
    RETURNING id INTO test_student;
    INSERT INTO enrollments(course_id, student_id) VALUES ('web-security', test_student);
    DELETE FROM students WHERE id = test_student;
    IF EXISTS (SELECT 1 FROM enrollments WHERE student_id = test_student) THEN
        RAISE EXCEPTION 'Student enrollment cascade is missing';
    END IF;
    UPDATE courses SET likes = likes + 1 WHERE id = 'api-design'
    RETURNING likes INTO actual_likes;
    IF actual_likes <> 12 THEN
        RAISE EXCEPTION 'Like increment failed';
    END IF;
    RAISE NOTICE 'PASS: seed counts, elective filter, empty courses, constraints, cascade and likes';
END $$;
ROLLBACK;
-- Identity sequences can advance despite ROLLBACK; gaps are normal.
SELECT (SELECT count(*) FROM courses) AS courses,
       (SELECT count(*) FROM students) AS students,
       (SELECT count(*) FROM enrollments) AS enrollments;
