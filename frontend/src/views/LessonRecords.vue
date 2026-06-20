<template>
  <div>
    <div class="toolbar">
      <el-button type="primary" @click="openDialog()">记上课</el-button>
      <el-button type="success" @click="openBatchAttendanceDialog()">批量签到</el-button>
    </div>
    <el-table :data="list" size="small" border>
      <el-table-column prop="enrollment.student.name" label="学员" />
      <el-table-column prop="enrollment.course.name" label="课程" />
      <el-table-column prop="lesson_date" label="上课日期" width="110">
        <template #default="{ row }">{{ fmtDate(row.lesson_date) }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="getStatusTagType(row.status)" size="small">{{ getStatusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="content" label="上课内容" />
      <el-table-column prop="homework" label="作业" />
      <el-table-column label="操作" width="140">
        <template #default="{ row }">
          <el-button size="small" text @click="openDialog(row)">编辑</el-button>
          <el-button size="small" text type="danger" @click="remove(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑上课记录' : '记上课'" width="480px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="报名记录">
          <el-select v-model="form.enrollment_id" filterable style="width: 100%">
            <el-option v-for="e in activeEnrollments" :key="e.id" :label="e.student?.name + ' - ' + e.course?.name" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="上课日期">
          <el-date-picker v-model="form.lesson_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="form.status" style="width: 100%">
            <el-option label="出勤" value="attended" />
            <el-option label="缺勤" value="absent" />
            <el-option label="请假" value="leave" />
          </el-select>
        </el-form-item>
        <el-form-item label="上课内容"><el-input v-model="form.content" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="作业"><el-input v-model="form.homework" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submit">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchDialogVisible" title="批量签到" width="720px">
      <div v-if="!batchStep">
        <el-form :model="batchForm" label-width="100px">
          <el-form-item label="上课日期">
            <el-date-picker v-model="batchForm.lesson_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
          <el-form-item label="班级">
            <el-select v-model="batchForm.schedule_id" filterable style="width: 100%">
              <el-option v-for="s in schedules" :key="s.id" :label="s.course?.name + ' (' + s.classroom?.name + ') '" :value="s.id" />
            </el-select>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="batchDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="loadAttendanceStudents">查询学员</el-button>
        </template>
      </div>
      <div v-else>
        <div class="batch-toolbar">
          <el-button type="success" @click="setAllStatus('attended')">全选出勤</el-button>
          <el-button type="warning" @click="setAllStatus('leave')">全选请假</el-button>
          <el-button type="danger" @click="setAllStatus('absent')">全选缺勤</el-button>
        </div>
        <el-table :data="attendanceStudents" size="small" border>
          <el-table-column prop="student_name" label="学员" />
          <el-table-column prop="course_name" label="课程" />
          <el-table-column prop="used_lessons" label="已上课时" width="90">
            <template #default="{ row }">{{ row.used_lessons }}/{{ row.total_lessons }}</template>
          </el-table-column>
          <el-table-column label="出勤状态" width="110">
            <template #default="{ row }">
              <el-select v-model="row.status" style="width: 100%">
                <el-option label="出勤" value="attended" />
                <el-option label="请假" value="leave" />
                <el-option label="缺勤" value="absent" />
              </el-select>
            </template>
          </el-table-column>
        </el-table>
        <template #footer>
          <el-button @click="batchStep = 0; attendanceStudents = []">返回</el-button>
          <el-button type="primary" @click="submitBatchAttendance">提交签到</el-button>
        </template>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listLessonRecords, createLessonRecord, updateLessonRecord, deleteLessonRecord, getAttendanceStudents, batchAttendance } from '../api/lessonRecord.js'
import { listEnrollments } from '../api/enrollment.js'
import { listSchedules } from '../api/schedule.js'

const list = ref([])
const enrollments = ref([])
const schedules = ref([])
const dialogVisible = ref(false)
const form = ref({})

const batchDialogVisible = ref(false)
const batchStep = ref(0)
const batchForm = ref({ lesson_date: '', schedule_id: '' })
const attendanceStudents = ref([])

const activeEnrollments = computed(() => {
  return enrollments.value.filter(e => e.status === 'active')
})

function fmtDate(d) {
  if (!d) return '-'
  return d.split('T')[0]
}

function getStatusTagType(status) {
  const types = { attended: 'success', leave: 'warning', absent: 'danger' }
  return types[status] || 'info'
}

function getStatusLabel(status) {
  const labels = { attended: '出勤', leave: '请假', absent: '缺勤' }
  return labels[status] || status
}

async function load() {
  list.value = await listLessonRecords()
  enrollments.value = await listEnrollments()
  schedules.value = await listSchedules()
}

function openDialog(row = null) {
  form.value = row ? { ...row } : { status: 'attended' }
  dialogVisible.value = true
}

async function submit() {
  const data = { ...form.value }
  if (data.id) {
    await updateLessonRecord(data.id, data)
  } else {
    await createLessonRecord(data)
  }
  dialogVisible.value = false
  await load()
}

async function remove(id) {
  await ElMessageBox.confirm('确认删除该记录？', '提示', { type: 'warning' })
  await deleteLessonRecord(id)
  await load()
}

function openBatchAttendanceDialog() {
  batchDialogVisible.value = true
  batchStep.value = 0
  batchForm.value = { lesson_date: '', schedule_id: '' }
  attendanceStudents.value = []
}

async function loadAttendanceStudents() {
  if (!batchForm.value.lesson_date || !batchForm.value.schedule_id) {
    ElMessage.warning('请选择日期和班级')
    return
  }
  attendanceStudents.value = await getAttendanceStudents({
    schedule_id: batchForm.value.schedule_id,
    lesson_date: batchForm.value.lesson_date
  })
  attendanceStudents.value.forEach(s => {
    s.status = 'attended'
  })
  batchStep.value = 1
}

function setAllStatus(status) {
  attendanceStudents.value.forEach(s => {
    s.status = status
  })
}

async function submitBatchAttendance() {
  const records = attendanceStudents.value.map(s => ({
    enrollment_id: s.enrollment_id,
    status: s.status
  }))
  const result = await batchAttendance({
    schedule_id: batchForm.value.schedule_id,
    lesson_date: batchForm.value.lesson_date,
    records
  })
  ElMessage.success(result.message)
  batchDialogVisible.value = false
  batchStep.value = 0
  attendanceStudents.value = []
  await load()
}

onMounted(load)
</script>

<style scoped>
.toolbar { margin-bottom: 12px; }
.batch-toolbar { margin-bottom: 12px; display: flex; gap: 8px; }
.batch-toolbar .el-button { flex: 1; }
</style>