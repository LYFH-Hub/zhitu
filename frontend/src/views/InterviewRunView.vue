<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Bot, Flag, LoaderCircle, Send, StopCircle, UserRound } from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'

import { api } from '../api/client'
import { consumeSse } from '../api/sse'
import type { InterviewDetail, QuestionFeedbackIssue, StreamEvent } from '../types'
import { cleanQuestionText, showError } from '../utils'

const route = useRoute()
const router = useRouter()
const interview = ref<InterviewDetail | null>(null)
const loading = ref(true)
const busy = ref(false)
const answer = ref('')
const phase = ref('')
const streamingText = ref('')
const scrollArea = ref<HTMLElement | null>(null)
const questionFeedback = ref<Record<string, QuestionFeedbackIssue>>({})
const feedbackOptions: QuestionFeedbackIssue[] = ['相关', '太难', '太简单', '题目重复', '捏造经历']

const sessionId = computed(() => String(route.params.id))
const progress = computed(() => {
  if (!interview.value) return 0
  return Math.round((interview.value.question_count / interview.value.target_question_count) * 100)
})
const orderedMessages = computed(() => {
  if (!interview.value) return []
  return interview.value.messages
    .map((message, originalIndex) => ({ message, originalIndex }))
    .sort((left, right) => {
      const leftQuestion = left.message.question_index ?? Number.MAX_SAFE_INTEGER
      const rightQuestion = right.message.question_index ?? Number.MAX_SAFE_INTEGER
      if (leftQuestion !== rightQuestion) return leftQuestion - rightQuestion
      if (left.message.role !== right.message.role) {
        return left.message.role === 'assistant' ? -1 : 1
      }
      return left.originalIndex - right.originalIndex
    })
    .map(({ message }) => message)
})

onMounted(async () => {
  try {
    await refresh()
    if (interview.value?.status === 'FINISHED') {
      await router.replace(`/interviews/${sessionId.value}`)
      return
    }
    if (interview.value?.status === 'CREATED') await runStream(`/interviews/${sessionId.value}/start/stream`)
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    loading.value = false
  }
})

async function refresh(): Promise<void> {
  interview.value = await api.getInterview(sessionId.value)
  await scrollBottom()
}

async function submitAnswer(): Promise<void> {
  const content = answer.value.trim()
  if (!content || busy.value) return
  answer.value = ''
  try {
    await runStream(`/interviews/${sessionId.value}/answer/stream`, { answer: content })
  } catch (error) {
    answer.value = content
    ElMessage.error(showError(error))
  }
}

async function finishEarly(): Promise<void> {
  if (busy.value) return
  try {
    await ElMessageBox.confirm('系统将基于已完成的回答生成最终报告。', '提前结束面试', {
      confirmButtonText: '生成报告',
      cancelButtonText: '继续面试',
      type: 'warning',
    })
    await runStream(`/interviews/${sessionId.value}/finish/stream`)
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(showError(error))
  }
}

async function submitQuestionFeedback(messageId: string, issue: QuestionFeedbackIssue): Promise<void> {
  try {
    await api.saveQuestionFeedback(sessionId.value, messageId, { issue_type: issue })
    questionFeedback.value[messageId] = issue
    ElMessage.success('题目反馈已记录')
  } catch (error) {
    ElMessage.error(showError(error))
  }
}

async function runStream(path: string, body?: Record<string, unknown>): Promise<void> {
  busy.value = true
  streamingText.value = ''
  let streamError = ''
  let completeKind = ''
  try {
    await consumeSse(path, body, async (event: StreamEvent) => {
      if (event.event === 'phase') phase.value = String(event.data.message || '')
      if (event.event === 'token') {
        streamingText.value += String(event.data.content || '')
        await scrollBottom()
      }
      if (event.event === 'complete') completeKind = String(event.data.kind || '')
      if (event.event === 'error') streamError = String(event.data.message || '生成失败')
    })
    if (streamError) throw new Error(streamError)
    if (completeKind === 'report') {
      await router.replace(`/interviews/${sessionId.value}`)
      return
    }
    await refresh()
  } finally {
    busy.value = false
    phase.value = ''
    streamingText.value = ''
  }
}

async function scrollBottom(): Promise<void> {
  await nextTick()
  scrollArea.value?.scrollTo({ top: scrollArea.value.scrollHeight, behavior: 'smooth' })
}
</script>

<template>
  <div class="interview-room">
    <header class="room-header">
      <button class="icon-button" type="button" title="返回" @click="router.push('/interviews')">
        <ArrowLeft :size="20" />
      </button>
      <div class="room-title">
        <strong>{{ interview?.position || interview?.skill_name || '模拟面试' }}</strong>
        <span>{{ interview?.interview_round }} · {{ interview?.difficulty }}<template v-if="interview?.pressure_mode"> · 压力追问</template><template v-if="interview?.mode === 'FOCUSED'"> · 薄弱点专项复训</template><template v-if="interview?.resume_filename"> · {{ interview.resume_filename }}</template></span>
      </div>
      <el-button plain :disabled="busy || !interview" @click="finishEarly">
        <StopCircle :size="17" /> 提前结束
      </el-button>
    </header>

    <div v-if="loading" class="page-loading"><LoaderCircle class="spin" :size="26" />准备面试</div>

    <template v-else-if="interview">
      <section class="room-progress">
        <div>
          <strong>题目 {{ interview.question_count }} / {{ interview.target_question_count }}</strong>
          <span>{{ progress }}%</span>
        </div>
        <el-progress :percentage="progress" :show-text="false" :stroke-width="7" />
      </section>

      <section ref="scrollArea" class="conversation-list">
        <div v-if="!interview.messages.length && busy" class="generating-state">
          <LoaderCircle class="spin" :size="20" />{{ phase }}
        </div>
        <article
          v-for="message in orderedMessages"
          :key="message.id"
          :class="['message-row', message.role]"
        >
          <span class="message-avatar">
            <Bot v-if="message.role === 'assistant'" :size="18" />
            <UserRound v-else :size="18" />
          </span>
          <div>
            <div class="message-meta">
              <small>{{ message.role === 'assistant' ? `面试官 · 第 ${message.question_index} 题` : '我的回答' }}</small>
              <el-popover v-if="message.role === 'assistant'" trigger="click" placement="bottom-start" :width="190">
                <div class="feedback-options">
                  <button v-for="issue in feedbackOptions" :key="issue" type="button" :class="{ selected: questionFeedback[message.id] === issue }" @click="submitQuestionFeedback(message.id, issue)">{{ issue }}</button>
                </div>
                <template #reference><button class="message-feedback-button" type="button" title="反馈这道题"><Flag :size="13" />{{ questionFeedback[message.id] || '反馈' }}</button></template>
              </el-popover>
            </div>
            <p>{{ message.role === 'assistant' ? cleanQuestionText(message.content) : message.content }}</p>
          </div>
        </article>

        <article v-if="streamingText" class="message-row assistant streaming">
          <span class="message-avatar"><Bot :size="18" /></span>
          <div>
            <small>面试官 · 正在输入</small>
            <p>{{ cleanQuestionText(streamingText) }}<span class="cursor"></span></p>
          </div>
        </article>
      </section>

      <footer class="answer-dock">
        <div v-if="busy" class="phase-line"><LoaderCircle class="spin" :size="15" />{{ phase }}</div>
        <el-input
          v-model="answer"
          type="textarea"
          :rows="4"
          resize="none"
          maxlength="5000"
          show-word-limit
          placeholder="输入你的回答"
          :disabled="busy"
          @keydown.ctrl.enter.prevent="submitAnswer"
        />
        <el-button type="primary" :loading="busy" :disabled="!answer.trim()" @click="submitAnswer">
          <Send :size="17" /> 提交回答
        </el-button>
      </footer>
    </template>
  </div>
</template>
