<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Binary,
  Bot,
  Check,
  ChevronRight,
  Code2,
  Coffee,
  FileText,
  LoaderCircle,
  Monitor,
  Network,
  Plus,
  ShieldCheck,
  Sparkles,
  TestTube2,
  Trash2,
} from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'

import { api } from '../api/client'
import type {
  HealthStatus,
  InterviewOptions,
  ResumeSummary,
  RoleRecommendation,
  TargetRole,
} from '../types'
import { showError } from '../utils'

const router = useRouter()
const route = useRoute()
const loading = ref(true)
const starting = ref(false)
const options = ref<InterviewOptions>({
  skills: [],
  difficulties: [],
  question_counts: [],
  interview_rounds: [],
})
const roles = ref<TargetRole[]>([])
const resumes = ref<ResumeSummary[]>([])
const recommendations = ref<RoleRecommendation[]>([])
const recommending = ref(false)
const health = ref<HealthStatus | null>(null)
const targetRoleId = ref<string | null>(null)
const difficulty = ref('实习')
const questionCount = ref(8)
const interviewRound = ref('技术一面')
const pressureMode = ref(false)
const resumeId = ref<string | null>(null)
const customDialog = ref(false)
const customTitle = ref('')
const customSkillId = ref('ai-application')
const customSummary = ref('')
const customResponsibilities = ref('')
const customSkills = ref('')
const savingRole = ref(false)

const iconMap = {
  'ai-application': Bot,
  algorithm: Binary,
  'java-backend': Coffee,
  'python-backend': Code2,
  frontend: Monitor,
  'system-design': Network,
  'software-testing': ShieldCheck,
  'test-development': TestTube2,
}

const selectedRole = computed(() => roles.value.find((item) => item.id === targetRoleId.value))
const recommendationMap = computed(
  () => new Map(recommendations.value.map((item) => [item.role.id, item.evidence])),
)

onMounted(async () => {
  try {
    const [optionData, roleData, resumeData, healthData] = await Promise.all([
      api.options(),
      api.listRoles(),
      api.listResumes(),
      api.health(),
    ])
    options.value = optionData
    roles.value = roleData
    resumes.value = resumeData
    health.value = healthData
    targetRoleId.value = roleData[0]?.id || null
    const queryResume = typeof route.query.resume === 'string' ? route.query.resume : null
    if (queryResume && resumeData.some((item) => item.id === queryResume)) resumeId.value = queryResume
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    loading.value = false
  }
})

watch(resumeId, async (value) => {
  recommendations.value = []
  if (!value) return
  recommending.value = true
  try {
    recommendations.value = await api.recommendRoles(value)
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    recommending.value = false
  }
})

function selectRole(role: TargetRole): void {
  targetRoleId.value = role.id
}

async function createCustomRole(): Promise<void> {
  const skills = customSkills.value
    .split(/[,，]/)
    .map((item) => item.trim())
    .filter(Boolean)
  if (!customTitle.value.trim() || !customSummary.value.trim() || !customResponsibilities.value.trim() || !skills.length) {
    ElMessage.warning('请填写完整岗位信息')
    return
  }
  savingRole.value = true
  try {
    const role = await api.createRole({
      title: customTitle.value,
      skill_id: customSkillId.value,
      summary: customSummary.value,
      responsibilities: customResponsibilities.value,
      skills,
    })
    roles.value.push(role)
    targetRoleId.value = role.id
    customDialog.value = false
    customTitle.value = ''
    customSummary.value = ''
    customResponsibilities.value = ''
    customSkills.value = ''
    ElMessage.success('自定义岗位已保存')
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    savingRole.value = false
  }
}

async function removeCustomRole(role: TargetRole): Promise<void> {
  try {
    await ElMessageBox.confirm(`删除“${role.title}”？历史面试会保留岗位快照。`, '删除岗位', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await api.deleteRole(role.id)
    roles.value = roles.value.filter((item) => item.id !== role.id)
    if (targetRoleId.value === role.id) targetRoleId.value = roles.value[0]?.id || null
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(showError(error))
  }
}

async function startInterview(): Promise<void> {
  if (!selectedRole.value) return
  starting.value = true
  try {
    const interview = await api.createInterview({
      resume_id: resumeId.value,
      target_role_id: selectedRole.value.id,
      skill_id: selectedRole.value.skill_id,
      difficulty: difficulty.value,
      question_count: questionCount.value,
      interview_round: interviewRound.value,
      pressure_mode: pressureMode.value,
    })
    await router.push(`/interviews/${interview.id}/run`)
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    starting.value = false
  }
}
</script>

<template>
  <div class="page setup-page">
    <header class="page-header">
      <div>
        <span class="page-kicker">INTERVIEW SETUP</span>
        <h1>开始一场岗位模拟面试</h1>
        <p>先确定目标岗位，再选择面试轮次与练习参数。</p>
      </div>
      <div v-if="health" :class="['model-chip', { offline: !health.model_configured }]">
        <span></span>{{ health.model_configured ? health.llm_model : '模型未配置' }}
      </div>
    </header>

    <div v-if="loading" class="page-loading"><LoaderCircle class="spin" :size="26" />加载配置</div>

    <template v-else>
      <section class="setup-section">
        <div class="section-heading section-heading-action">
          <span class="step-number">01</span>
          <div><h2>选择目标岗位</h2><p>内置岗位和你的自定义岗位使用同一套面试流程</p></div>
          <el-button @click="customDialog = true"><Plus :size="17" />自定义岗位</el-button>
        </div>
        <div v-if="recommending" class="recommending-line"><LoaderCircle class="spin" :size="15" />正在根据简历推荐岗位</div>
        <div class="role-grid">
          <article
            v-for="role in roles"
            :key="role.id"
            role="button"
            tabindex="0"
            :class="['role-card', { selected: targetRoleId === role.id }]"
            @click="selectRole(role)"
            @keydown.enter="selectRole(role)"
          >
            <span class="role-card-top">
              <span class="skill-icon"><component :is="iconMap[role.skill_id as keyof typeof iconMap] || Bot" :size="21" /></span>
              <span class="role-copy"><strong>{{ role.title }}</strong><small>{{ role.summary }}</small></span>
              <span class="skill-check"><Check :size="14" /></span>
            </span>
            <span class="role-tags"><i v-for="skill in role.skills.slice(0, 4)" :key="skill">{{ skill }}</i></span>
            <span v-if="recommendationMap.has(role.id)" class="recommendation-badge" :title="recommendationMap.get(role.id)?.join('；')">
              <Sparkles :size="13" />简历推荐
            </span>
            <button
              v-if="role.is_custom"
              type="button"
              class="role-delete"
              title="删除自定义岗位"
              @click.stop="removeCustomRole(role)"
            ><Trash2 :size="15" /></button>
          </article>
        </div>
        <div v-if="selectedRole && recommendationMap.get(selectedRole.id)" class="recommendation-evidence">
          <Sparkles :size="15" />
          <span>推荐依据：{{ recommendationMap.get(selectedRole.id)?.join('；') }}</span>
        </div>
      </section>

      <section class="setup-section setup-controls">
        <div class="section-heading">
          <span class="step-number">02</span>
          <div><h2>设置面试场景</h2><p>{{ selectedRole?.responsibilities }}</p></div>
        </div>
        <div class="control-grid scenario-controls">
          <label class="field-group round-field">
            <span>面试轮次</span>
            <el-segmented v-model="interviewRound" :options="options.interview_rounds" />
          </label>
          <label class="field-group">
            <span>难度</span>
            <el-segmented v-model="difficulty" :options="options.difficulties" />
          </label>
          <label class="field-group">
            <span>题目数量</span>
            <el-segmented v-model="questionCount" :options="options.question_counts" />
          </label>
          <label class="field-group resume-field">
            <span>关联简历 <small>可选，选择后自动推荐岗位</small></span>
            <el-select v-model="resumeId" clearable placeholder="不使用简历，进行岗位通用面试">
              <el-option v-for="resume in resumes" :key="resume.id" :label="resume.filename" :value="resume.id">
                <span class="resume-option"><FileText :size="15" />{{ resume.filename }}</span>
              </el-option>
            </el-select>
          </label>
          <label class="field-group pressure-field">
            <span>压力追问 <small>只追问依据，不使用攻击性表达</small></span>
            <el-switch v-model="pressureMode" inline-prompt active-text="开" inactive-text="关" />
          </label>
        </div>
      </section>

      <footer class="setup-action">
        <div>
          <strong>{{ selectedRole?.title }} · {{ interviewRound }} · {{ questionCount }} 题</strong>
          <span>{{ resumeId ? '已启用简历 RAG' : '岗位通用面试' }}<template v-if="pressureMode"> · 压力追问</template></span>
        </div>
        <el-button type="primary" size="large" :loading="starting" :disabled="!health?.model_configured || !selectedRole" @click="startInterview">
          开始面试 <ChevronRight :size="18" />
        </el-button>
      </footer>
    </template>

    <el-dialog v-model="customDialog" title="创建自定义岗位" width="min(620px, 92vw)">
      <div class="custom-role-form">
        <label><span>岗位名称</span><el-input v-model="customTitle" maxlength="80" placeholder="例如：RAG应用开发实习生" /></label>
        <label><span>所属方向</span><el-select v-model="customSkillId"><el-option v-for="skill in options.skills" :key="skill.id" :label="skill.name" :value="skill.id" /></el-select></label>
        <label><span>岗位简介</span><el-input v-model="customSummary" maxlength="255" placeholder="一句话说明岗位重点" /></label>
        <label><span>岗位职责</span><el-input v-model="customResponsibilities" type="textarea" :rows="4" maxlength="1500" show-word-limit placeholder="直接粘贴或手动填写岗位职责，不进行JD自动解析" /></label>
        <label><span>核心技能</span><el-input v-model="customSkills" placeholder="使用逗号分隔，例如：Python, RAG, FastAPI" /></label>
      </div>
      <template #footer><el-button @click="customDialog = false">取消</el-button><el-button type="primary" :loading="savingRole" @click="createCustomRole">保存岗位</el-button></template>
    </el-dialog>
  </div>
</template>
