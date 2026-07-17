<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  Download,
  Dumbbell,
  FileText,
  Lightbulb,
  LoaderCircle,
  MessageSquareText,
  Target,
} from 'lucide-vue-next'
import { ElMessage } from 'element-plus'

import { api } from '../api/client'
import type { InterviewDetail, InterviewReport } from '../types'
import { cleanQuestionText, formatDate, showError } from '../utils'

const route = useRoute()
const router = useRouter()
const interview = ref<InterviewDetail | null>(null)
const report = ref<InterviewReport | null>(null)
const loading = ref(true)
const practicing = ref(false)
const downloading = ref(false)
const feedbackRating = ref(0)
const feedbackComment = ref('')
const savingFeedback = ref(false)
const feedbackSubmitted = ref(false)

onMounted(async () => {
  try {
    const id = String(route.params.id)
    interview.value = await api.getInterview(id)
    if (interview.value.status !== 'FINISHED') {
      await router.replace(`/interviews/${id}/run`)
      return
    }
    const [loadedReport, feedback] = await Promise.all([
      api.getReport(id),
      api.getFeedback(id),
    ])
    report.value = loadedReport
    if (feedback.interview) {
      feedbackRating.value = feedback.interview.rating
      feedbackComment.value = feedback.interview.comment || ''
      feedbackSubmitted.value = true
    }
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    loading.value = false
  }
})

async function startFocusedPractice(): Promise<void> {
  if (!interview.value) return
  practicing.value = true
  try {
    const created = await api.createFocusedPractice(interview.value.id)
    ElMessage.success('已根据本次薄弱点生成专项训练')
    await router.push(`/interviews/${created.id}/run`)
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    practicing.value = false
  }
}

async function saveFeedback(): Promise<void> {
  if (!interview.value || feedbackRating.value < 1) {
    ElMessage.warning('请先选择 1 到 5 星')
    return
  }
  savingFeedback.value = true
  try {
    await api.saveInterviewFeedback(interview.value.id, {
      rating: feedbackRating.value,
      comment: feedbackComment.value.trim() || undefined,
    })
    feedbackSubmitted.value = true
    ElMessage.success('评价已保存，感谢你的反馈')
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    savingFeedback.value = false
  }
}

async function downloadPdf(): Promise<void> {
  if (!interview.value) return
  downloading.value = true
  try {
    await api.downloadReportPdf(interview.value.id, `${interview.value.skill_name}模拟面试报告.pdf`)
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    downloading.value = false
  }
}
</script>

<template>
  <div class="page report-page">
    <div v-if="loading" class="page-loading"><LoaderCircle class="spin" :size="24" />加载报告</div>
    <template v-else-if="interview && report">
      <header class="detail-header report-header">
        <button class="icon-button" type="button" title="返回" @click="router.push('/interviews')"><ArrowLeft :size="20" /></button>
        <div class="detail-title">
          <div>
            <h1>{{ interview.position }}面试报告</h1>
            <p>{{ interview.interview_round }} · {{ interview.difficulty }} · {{ formatDate(report.created_at) }}<template v-if="interview.resume_filename"> · {{ interview.resume_filename }}</template></p>
          </div>
        </div>
        <div class="detail-actions">
          <el-button :loading="downloading" @click="downloadPdf"><Download :size="17" />导出 PDF</el-button>
          <el-button type="primary" :loading="practicing" @click="startFocusedPractice">
            <Dumbbell :size="17" />薄弱点复训
          </el-button>
        </div>
      </header>

      <section class="score-hero">
        <div class="score-ring"><strong>{{ report.overall_score }}</strong><span>综合得分</span></div>
        <div class="score-summary">
          <span>FINAL REVIEW</span>
          <h2>面试综合评价</h2>
          <p>{{ report.summary }}</p>
          <div class="score-meta">
            <span>{{ interview.question_reviews.length }} 题已评估</span>
            <span>{{ interview.follow_up_count }} 次智能追问</span>
            <span>{{ interview.resume_id ? '简历 RAG' : '通用面试' }}</span>
            <span v-if="interview.duration_minutes">{{ interview.duration_minutes }} 分钟</span>
            <span v-if="interview.pressure_mode">压力追问</span>
            <span v-if="interview.mode === 'FOCUSED'">专项复训</span>
          </div>
        </div>
      </section>

      <section v-if="Object.keys(report.dimensions).length" class="dimension-report">
        <div class="section-title-row"><div><Target :size="19" /><h2>能力维度</h2></div><span>基于本场实际回答</span></div>
        <div class="dimension-report-grid">
          <div v-for="(score, name) in report.dimensions" :key="name" class="dimension-report-item">
            <div><span>{{ name }}</span><strong>{{ score }}</strong></div>
            <el-progress :percentage="score" :show-text="false" :stroke-width="7" />
          </div>
        </div>
      </section>

      <div class="review-columns">
        <section class="review-block strength-block">
          <div class="review-heading"><span><CheckCircle2 :size="19" /></span><h2>表现优势</h2></div>
          <ul><li v-for="item in report.strengths" :key="item">{{ item }}</li></ul>
        </section>
        <section class="review-block improve-block">
          <div class="review-heading"><span><Target :size="19" /></span><h2>待提升项</h2></div>
          <ul><li v-for="item in report.weaknesses" :key="item">{{ item }}</li></ul>
        </section>
      </div>

      <section class="action-plan">
        <div class="review-heading"><span><Lightbulb :size="19" /></span><h2>行动建议</h2></div>
        <ol><li v-for="(item, index) in report.suggestions" :key="item"><span>{{ index + 1 }}</span>{{ item }}</li></ol>
      </section>

      <section class="question-review-section">
        <div class="section-title-row">
          <div><MessageSquareText :size="19" /><h2>逐题复盘</h2></div>
          <span>{{ report.question_reviews.length }} 道问答</span>
        </div>

        <details
          v-for="(item, index) in report.question_reviews"
          :key="item.question_index"
          class="question-review"
          :open="index === 0"
        >
          <summary>
            <span class="question-number">{{ item.question_index }}</span>
            <span class="question-title">{{ cleanQuestionText(item.question) }}</span>
            <strong :class="['question-score', { high: (item.score || 0) >= 80 }]">{{ item.score ?? 0 }} 分</strong>
            <ChevronDown :size="18" />
          </summary>
          <div class="question-body">
            <div class="answer-block"><h3>你的回答</h3><p>{{ item.answer }}</p></div>
            <div class="evaluation-block">
              <h3>AI 评价</h3><p>{{ item.evaluation }}</p>
              <div class="mini-columns">
                <div><strong>回答亮点</strong><ul><li v-for="value in item.strengths" :key="value">{{ value }}</li></ul></div>
                <div><strong>可以补充</strong><ul><li v-for="value in item.improvements" :key="value">{{ value }}</li></ul></div>
              </div>
            </div>
            <div class="reference-block"><h3><FileText :size="16" />参考回答</h3><p>{{ item.reference_answer }}</p></div>
          </div>
        </details>
      </section>

      <section class="report-feedback">
        <div>
          <span class="page-kicker">FEEDBACK</span>
          <h2>{{ feedbackSubmitted ? '修改本次评价' : '这次模拟面试有帮助吗？' }}</h2>
          <p>评价会进入匿名业务指标，用于判断题目和流程是否需要改进。</p>
        </div>
        <form @submit.prevent="saveFeedback">
          <el-rate v-model="feedbackRating" size="large" show-text />
          <el-input
            v-model="feedbackComment"
            type="textarea"
            :rows="3"
            maxlength="1000"
            show-word-limit
            placeholder="可选：告诉我们哪部分最有帮助，或哪里需要改进"
          />
          <el-button native-type="submit" type="primary" :loading="savingFeedback">
            {{ feedbackSubmitted ? '更新评价' : '提交评价' }}
          </el-button>
        </form>
      </section>
    </template>
  </div>
</template>
