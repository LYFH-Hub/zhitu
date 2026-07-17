<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  Activity,
  BarChart3,
  CheckCircle2,
  ChevronRight,
  Clock3,
  History,
  LoaderCircle,
  Play,
  RotateCcw,
  Search,
  Target,
  Trash2,
} from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'

import { api } from '../api/client'
import type { InterviewAnalytics, InterviewOptions, InterviewStats, InterviewSummary } from '../types'
import { formatDate, showError, statusText } from '../utils'

const router = useRouter()
const interviews = ref<InterviewSummary[]>([])
const stats = ref<InterviewStats>({
  total: 0,
  completed: 0,
  in_progress: 0,
  average_score: 0,
  started: 0,
  completion_rate: 0,
  average_duration_minutes: 0,
  p95_first_token_ms: 0,
  average_feedback_rating: 0,
  question_feedback_count: 0,
  interview_feedback_count: 0,
})
const analytics = ref<InterviewAnalytics>({
  skill_stats: [],
  score_trend: [],
  weak_points: [],
  focused_sessions: 0,
  average_improvement: null,
  dimension_averages: [],
})
const options = ref<InterviewOptions>({ skills: [], difficulties: [], question_counts: [], interview_rounds: [] })
const loading = ref(true)
const query = ref('')
const status = ref('')
const skillId = ref('')

onMounted(async () => {
  try {
    options.value = await api.options()
    await load()
  } catch (error) {
    ElMessage.error(showError(error))
  }
})

async function load(): Promise<void> {
  loading.value = true
  try {
    const [items, statData, analyticsData] = await Promise.all([
      api.listInterviews({ query: query.value, status: status.value, skill_id: skillId.value }),
      api.interviewStats(),
      api.interviewAnalytics(),
    ])
    interviews.value = items
    stats.value = statData
    analytics.value = analyticsData
  } finally {
    loading.value = false
  }
}

function open(item: InterviewSummary): void {
  router.push(item.status === 'FINISHED' ? `/interviews/${item.id}` : `/interviews/${item.id}/run`)
}

async function restart(item: InterviewSummary): Promise<void> {
  try {
    await ElMessageBox.confirm('当前问答将被清空，并从第一题重新开始。', '重新开始面试', {
      confirmButtonText: '重新开始',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await api.restartInterview(item.id)
    await router.push(`/interviews/${item.id}/run`)
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(showError(error))
  }
}

async function remove(item: InterviewSummary): Promise<void> {
  try {
    await ElMessageBox.confirm('删除后无法恢复该面试和报告。', '删除面试记录', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await api.deleteInterview(item.id)
    ElMessage.success('面试记录已删除')
    await load()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(showError(error))
  }
}
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <span class="page-kicker">INTERVIEW HISTORY</span>
        <h1>面试记录</h1>
        <p>继续未完成面试，或查看完整复盘报告。</p>
      </div>
      <el-button type="primary" @click="router.push('/interviews/new')"><Play :size="17" />新建面试</el-button>
    </header>

    <section class="stats-grid">
      <div class="stat-item"><span><History :size="20" /></span><div><small>全部面试</small><strong>{{ stats.total }}</strong></div></div>
      <div class="stat-item success"><span><CheckCircle2 :size="20" /></span><div><small>已完成</small><strong>{{ stats.completed }}</strong></div></div>
      <div class="stat-item warning"><span><Clock3 :size="20" /></span><div><small>待完成</small><strong>{{ stats.in_progress }}</strong></div></div>
      <div class="stat-item score"><span><BarChart3 :size="20" /></span><div><small>平均分</small><strong>{{ stats.average_score || '--' }}</strong></div></div>
    </section>

    <section class="operation-strip">
      <div><small>完成率</small><strong>{{ stats.completion_rate || '--' }}<i v-if="stats.completion_rate">%</i></strong></div>
      <div><small>平均时长</small><strong>{{ stats.average_duration_minutes || '--' }}<i v-if="stats.average_duration_minutes">分钟</i></strong></div>
      <div><small>首Token P95</small><strong>{{ stats.p95_first_token_ms || '--' }}<i v-if="stats.p95_first_token_ms">ms</i></strong></div>
      <div><small>用户评价</small><strong>{{ stats.average_feedback_rating || '--' }}<i v-if="stats.average_feedback_rating">/ 5</i></strong></div>
      <div><small>反馈样本</small><strong>{{ stats.question_feedback_count + stats.interview_feedback_count }}</strong></div>
    </section>

    <section v-if="analytics.skill_stats.length" :class="['analytics-band', { 'has-dimensions': analytics.dimension_averages.length }]">
      <div v-if="analytics.dimension_averages.length" class="analytics-panel">
        <div class="analytics-heading">
          <span><BarChart3 :size="18" /></span>
          <div><h2>能力维度</h2><p>所有已完成面试的平均表现</p></div>
        </div>
        <div class="skill-score-list">
          <div v-for="item in analytics.dimension_averages" :key="item.name" class="skill-score-row dimension-row">
            <span>{{ item.name }}</span>
            <div><i :style="{ width: `${item.average_score}%` }"></i></div>
            <strong>{{ item.average_score }}</strong>
          </div>
        </div>
      </div>
      <div class="analytics-panel">
        <div class="analytics-heading">
          <span><Activity :size="18" /></span>
          <div><h2>方向能力</h2><p>基于已完成面试的真实得分</p></div>
        </div>
        <div class="skill-score-list">
          <div v-for="item in analytics.skill_stats" :key="item.skill_id" class="skill-score-row">
            <span>{{ item.skill_name }} <small>{{ item.sessions }} 场</small></span>
            <div><i :style="{ width: `${item.average_score}%` }"></i></div>
            <strong>{{ item.average_score }}</strong>
          </div>
        </div>
      </div>
      <div class="analytics-panel">
        <div class="analytics-heading">
          <span><Target :size="18" /></span>
          <div><h2>高频薄弱点</h2><p>复训 {{ analytics.focused_sessions }} 场<template v-if="analytics.average_improvement !== null"> · 平均变化 {{ analytics.average_improvement >= 0 ? '+' : '' }}{{ analytics.average_improvement }} 分</template></p></div>
        </div>
        <div class="weak-point-list">
          <span v-for="item in analytics.weak_points" :key="item.text">{{ item.text }} <b>×{{ item.count }}</b></span>
          <span v-if="!analytics.weak_points.length">完成更多面试后生成薄弱点统计</span>
        </div>
        <div class="trend-strip" aria-label="最近得分趋势">
          <i
            v-for="item in analytics.score_trend"
            :key="item.session_id"
            :style="{ height: `${Math.max(12, item.score)}%` }"
            :class="{ focused: item.mode === 'FOCUSED' }"
            :title="`${item.skill_name} ${item.score}分`"
          ></i>
        </div>
      </div>
    </section>

    <section class="filter-bar">
      <div class="search-box wide">
        <Search :size="18" />
        <input v-model="query" placeholder="搜索岗位、方向或简历" @keyup.enter="load" />
      </div>
      <el-select v-model="status" clearable placeholder="全部状态" @change="load">
        <el-option label="待开始" value="CREATED" />
        <el-option label="进行中" value="RUNNING" />
        <el-option label="已完成" value="FINISHED" />
      </el-select>
      <el-select v-model="skillId" clearable placeholder="全部方向" @change="load">
        <el-option v-for="skill in options.skills" :key="skill.id" :label="skill.name" :value="skill.id" />
      </el-select>
      <el-button @click="load">查询</el-button>
    </section>

    <section class="data-panel">
      <div v-if="loading" class="page-loading"><LoaderCircle class="spin" :size="24" />加载记录</div>
      <div v-else-if="!interviews.length" class="empty-state">
        <span><History :size="28" /></span><h2>没有匹配的面试</h2><p>调整筛选条件或创建一场新面试。</p>
      </div>
      <div v-else class="table-scroll">
        <table class="data-table interview-table">
          <thead><tr><th>目标岗位</th><th>面试场景</th><th>进度</th><th>状态</th><th>得分</th><th>时间</th><th aria-label="操作"></th></tr></thead>
          <tbody>
            <tr v-for="item in interviews" :key="item.id" @click="open(item)">
              <td><strong>{{ item.position }}</strong><small class="cell-subtitle">{{ item.skill_name }}<template v-if="item.resume_filename"> · {{ item.resume_filename }}</template></small></td>
              <td>{{ item.interview_round }}<small class="cell-subtitle">{{ item.difficulty }}<template v-if="item.pressure_mode"> · 压力追问</template><template v-if="item.mode === 'FOCUSED'"> · 专项复训</template></small></td>
              <td>{{ item.question_count }} / {{ item.target_question_count }}</td>
              <td><span :class="['status-badge', item.status.toLowerCase()]">{{ statusText(item.status) }}</span></td>
              <td><strong :class="['score-text', { muted: item.overall_score === null }]">{{ item.overall_score ?? '--' }}</strong></td>
              <td>{{ formatDate(item.created_at) }}<small v-if="item.duration_minutes" class="cell-subtitle">{{ item.duration_minutes }} 分钟</small></td>
              <td>
                <div class="row-actions">
                  <button v-if="item.status !== 'FINISHED'" type="button" title="重新开始" @click.stop="restart(item)"><RotateCcw :size="17" /></button>
                  <button type="button" title="删除" @click.stop="remove(item)"><Trash2 :size="17" /></button>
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
