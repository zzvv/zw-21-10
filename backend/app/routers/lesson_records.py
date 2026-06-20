from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date
from app.core.database import get_db
from app.models.models import LessonRecord, Enrollment, CourseSchedule, Course, Student
from app.schemas.schemas import LessonRecordOut, LessonRecordCreate, AttendanceStudent, BatchAttendanceRequest, BatchAttendanceResponse
from app.routers.auth import get_current_user, require_role

router = APIRouter()

@router.get("", response_model=List[LessonRecordOut])
def list_records(enrollment_id: Optional[int] = None, start: Optional[date] = None, end: Optional[date] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    q = db.query(LessonRecord).order_by(LessonRecord.lesson_date.desc())
    if enrollment_id: q = q.filter(LessonRecord.enrollment_id == enrollment_id)
    if start: q = q.filter(LessonRecord.lesson_date >= start)
    if end: q = q.filter(LessonRecord.lesson_date <= end)
    return q.all()

@router.post("", response_model=LessonRecordOut)
def create_record(data: LessonRecordCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    r = LessonRecord(**data.dict()); db.add(r); db.commit(); db.refresh(r); return r

@router.put("/{rid}", response_model=LessonRecordOut)
def update_record(rid: int, data: LessonRecordCreate, db: Session = Depends(get_db), _=require_role("admin", "manager", "teacher")):
    r = db.query(LessonRecord).filter(LessonRecord.id == rid).first()
    if not r: raise HTTPException(status_code=404, detail="记录不存在")
    for k, v in data.dict().items(): setattr(r, k, v)
    db.commit(); db.refresh(r); return r

@router.delete("/{rid}")
def delete_record(rid: int, db: Session = Depends(get_db), _=require_role("admin", "manager")):
    r = db.query(LessonRecord).filter(LessonRecord.id == rid).first()
    if not r: raise HTTPException(status_code=404, detail="记录不存在")
    db.delete(r); db.commit()
    return {"message": "记录已删除"}

@router.get("/attendance", response_model=List[AttendanceStudent])
def get_attendance_students(schedule_id: int, lesson_date: date, db: Session = Depends(get_db), _=require_role("admin", "manager", "teacher")):
    q = db.query(Enrollment).filter(Enrollment.schedule_id == schedule_id, Enrollment.status == 'active')
    q = q.join(Student).join(Course).join(CourseSchedule)
    students = []
    for e in q.all():
        existing_record = db.query(LessonRecord).filter(
            LessonRecord.enrollment_id == e.id,
            LessonRecord.lesson_date == lesson_date
        ).first()
        if not existing_record:
            students.append(AttendanceStudent(
                enrollment_id=e.id,
                student_id=e.student_id,
                student_name=e.student.name,
                course_name=e.course.name,
                used_lessons=e.used_lessons,
                total_lessons=e.total_lessons
            ))
    return students

@router.post("/attendance/batch", response_model=BatchAttendanceResponse)
def batch_attendance(data: BatchAttendanceRequest, db: Session = Depends(get_db), _=require_role("admin", "manager", "teacher")):
    success_count = 0
    failed_count = 0
    
    for item in data.records:
        enrollment = db.query(Enrollment).filter(Enrollment.id == item.enrollment_id).first()
        if not enrollment or enrollment.status != 'active':
            failed_count += 1
            continue
            
        existing_record = db.query(LessonRecord).filter(
            LessonRecord.enrollment_id == item.enrollment_id,
            LessonRecord.lesson_date == data.lesson_date
        ).first()
        
        if existing_record:
            failed_count += 1
            continue
            
        record = LessonRecord(
            enrollment_id=item.enrollment_id,
            lesson_date=data.lesson_date,
            status=item.status
        )
        db.add(record)
        
        if item.status == 'attended':
            if enrollment.used_lessons < enrollment.total_lessons:
                enrollment.used_lessons += 1
                if enrollment.used_lessons >= enrollment.total_lessons:
                    enrollment.status = "completed"
        
        success_count += 1
    
    db.commit()
    return BatchAttendanceResponse(
        success_count=success_count,
        failed_count=failed_count,
        message=f"批量签到完成，成功{success_count}人，失败{failed_count}人"
    )
