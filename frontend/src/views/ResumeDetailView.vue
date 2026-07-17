<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, FileText, LoaderCircle, MessageSquareText, Trash2 } from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'

import { api } from '../api/client'
import type { ResumeDetail } from '../types'
import { formatDate, showError, statusText } from '../utils'

const route = useRoute()
const router = useRouter()
const resume = ref<ResumeDetail | null>(null)
const loading = ref(true)

onMounted(async () => {
  try {
    resume.value = await api.getResume(String(route.params.id))
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    loading.value = false
  }
})

async function remove(): Promise<void> {
  if (!resume.value) return
  try {
    await ElMessageBox.confirm('删除简历后，历史面试和报告仍会保留。', '删除简历', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await api.deleteResume(resume.value.id)
    ElMessage.success('简历已删除')
    await router.replace('/resumes')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(showError(error))
  }
}
</script>

<template>
  <div class="page detail-page">
    <div v-if="loading" class="page-loading"><LoaderCircle class="spin" :size="24" />加载简历</div>
    <template v-else-if="resume">
      <header class="detail-header">
        <button class="icon-button" type="button" title="返回" @click="router.push('/resumes')">
          <ArrowLeft :size="20" />
        </button>
        <div class="detail-title">
          <span class="detail-icon"><FileText :size="23" /></span>
          <div>
            <h1>{{ resume.filename }}</h1>
            <p>{{ formatDate(resume.created_at) }} · {{ resume.parser === 'ocr' ? '扫描件 OCR' : '文本解析' }} · {{ resume.chunk_count }} 个向量片段</p>
          </div>
        </div>
        <div class="detail-actions">
          <el-button @click="remove"><Trash2 :size="17" />删除</el-button>
          <el-button type="primary" @click="router.push(`/interviews/new?resume=${resume.id}`)">
            <MessageSquareText :size="17" />使用此简历面试
          </el-button>
        </div>
      </header>

      <div class="resume-detail-grid">
        <section class="content-section">
          <div class="section-title-row"><h2>解析内容</h2><span>{{ resume.content.length }} 字符</span></div>
          <div class="resume-content">{{ resume.content }}</div>
        </section>

        <aside class="linked-section">
          <div class="section-title-row"><h2>关联面试</h2><span>{{ resume.interviews.length }} 场</span></div>
          <div v-if="!resume.interviews.length" class="compact-empty">暂无关联面试</div>
          <template v-else>
            <button
              v-for="item in resume.interviews"
              :key="item.id"
              type="button"
              class="linked-interview"
              @click="router.push(item.status === 'FINISHED' ? `/interviews/${item.id}` : `/interviews/${item.id}/run`)"
            >
              <span>
                <strong>{{ item.skill_name }} · {{ item.difficulty }}</strong>
                <small>{{ formatDate(item.created_at) }}</small>
              </span>
              <span :class="['status-badge', item.status.toLowerCase()]">
                {{ item.overall_score ?? statusText(item.status) }}<template v-if="item.overall_score"> 分</template>
              </span>
            </button>
          </template>
        </aside>
      </div>
    </template>
  </div>
</template>
