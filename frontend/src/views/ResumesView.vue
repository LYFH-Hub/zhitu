<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ChevronRight,
  FileSearch,
  FileText,
  LoaderCircle,
  Search,
  Trash2,
  Upload,
} from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'

import { api } from '../api/client'
import type { ResumeJob, ResumeSummary } from '../types'
import { formatDate, showError } from '../utils'

const router = useRouter()
const resumes = ref<ResumeSummary[]>([])
const loading = ref(true)
const query = ref('')
const fileInput = ref<HTMLInputElement | null>(null)
const uploadProgress = ref(0)
const uploadStage = ref('')
const uploading = ref(false)
const failedJob = ref<ResumeJob | null>(null)

onMounted(loadResumes)

async function loadResumes(): Promise<void> {
  loading.value = true
  try {
    resumes.value = await api.listResumes(query.value)
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    loading.value = false
  }
}

async function upload(file?: File): Promise<void> {
  if (!file) return
  if (!file.name.toLowerCase().endsWith('.pdf')) {
    ElMessage.warning('请选择 PDF 文件')
    return
  }
  uploading.value = true
  failedJob.value = null
  uploadProgress.value = 1
  uploadStage.value = '正在上传 PDF'
  try {
    const result = await api.uploadResume(file, (percent) => {
      uploadProgress.value = percent
    })
    await monitorJob(result.job_id)
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    uploading.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}

async function monitorJob(jobId: string): Promise<void> {
  while (true) {
    const job = await api.getResumeJob(jobId)
    uploadProgress.value = job.progress
    uploadStage.value = job.message
    if (job.status === 'SUCCEEDED') {
      ElMessage.success('简历解析和向量化完成')
      await loadResumes()
      return
    }
    if (job.status === 'FAILED') {
      failedJob.value = job
      throw new Error(job.error || '简历处理失败')
    }
    await new Promise((resolve) => window.setTimeout(resolve, 1000))
  }
}

async function retryFailedJob(): Promise<void> {
  if (!failedJob.value) return
  const jobId = failedJob.value.id
  uploading.value = true
  failedJob.value = null
  try {
    await api.retryResumeJob(jobId)
    await monitorJob(jobId)
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    uploading.value = false
  }
}

async function removeResume(item: ResumeSummary): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `删除“${item.filename}”？关联的历史面试会保留。`,
      '删除简历',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' },
    )
    await api.deleteResume(item.id)
    ElMessage.success('简历已删除')
    await loadResumes()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(showError(error))
  }
}
</script>

<template>
  <div class="page">
    <header class="page-header list-header">
      <div>
        <span class="page-kicker">RESUME LIBRARY</span>
        <h1>简历管理</h1>
        <p>管理已解析和向量化的 PDF 简历。</p>
      </div>
      <div class="header-actions">
        <div class="search-box">
          <Search :size="18" />
          <input v-model="query" placeholder="搜索简历" @keyup.enter="loadResumes" />
        </div>
        <input
          ref="fileInput"
          class="visually-hidden"
          type="file"
          accept="application/pdf,.pdf"
          @change="upload(($event.target as HTMLInputElement).files?.[0])"
        />
        <el-button type="primary" :loading="uploading" @click="fileInput?.click()">
          <Upload :size="17" /> 上传简历
        </el-button>
      </div>
    </header>

    <section v-if="uploading" class="upload-progress-band">
      <div>
        <span>{{ uploadStage }}</span>
        <strong>{{ uploadProgress }}%</strong>
      </div>
      <el-progress :percentage="uploadProgress" :show-text="false" :stroke-width="7" />
    </section>
    <section v-else-if="failedJob" class="upload-progress-band upload-failed">
      <div>
        <span>{{ failedJob.error || '简历处理失败' }}</span>
        <el-button size="small" @click="retryFailedJob">重新处理</el-button>
      </div>
    </section>

    <section class="data-panel">
      <div v-if="loading" class="page-loading"><LoaderCircle class="spin" :size="24" />加载简历</div>
      <div v-else-if="!resumes.length" class="empty-state">
        <span><FileSearch :size="28" /></span>
        <h2>还没有简历</h2>
        <p>上传 PDF 后即可用于个性化模拟面试。</p>
        <el-button type="primary" @click="fileInput?.click()"><Upload :size="17" />上传 PDF</el-button>
      </div>
      <div v-else class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>简历文件</th>
              <th>解析方式</th>
              <th>向量片段</th>
              <th>关联面试</th>
              <th>上传时间</th>
              <th aria-label="操作"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in resumes" :key="item.id" @click="router.push(`/resumes/${item.id}`)">
              <td>
                <div class="file-cell">
                  <span><FileText :size="19" /></span>
                  <div><strong>{{ item.filename }}</strong><small>{{ item.preview }}</small></div>
                </div>
              </td>
              <td><span class="soft-badge">{{ item.parser === 'ocr' ? 'OCR' : '文本解析' }}</span></td>
              <td>{{ item.chunk_count }}</td>
              <td>{{ item.interview_count }} 场</td>
              <td>{{ formatDate(item.created_at) }}</td>
              <td>
                <div class="row-actions">
                  <button type="button" title="删除" @click.stop="removeResume(item)"><Trash2 :size="17" /></button>
                  <ChevronRight :size="18" />
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
