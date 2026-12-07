# 状态复用契约（P1 独立实现）
逻辑类型 concepts / questions / attempts；不强制三张表。
concept: course_id, concept_id, version, prerequisites, mastery, review_item_refs.
question: course_id, question_id, version, concept_refs, source_ref, frozen_rubric_ref, test_ref.
attempt: attempt_id, course_id, question_id/version, timestamp, answer_ref, result, assistance, error_tags, evidence_ref, validity, review_event.
错题、报告、复习队列从证据派生，不复制权威状态。FSRS card/review log 可按其原生结构独立存储。
统一写入口需要幂等、原子提交、课程隔离和失败回滚；同一事件不能重复计算。未确认的旧成绩仅作历史证据。
资料缓存可用 Coach；禁止使用其原生 grade/answer/done/note/mistakes 作为权威。阅读进度另由资料层管理。
