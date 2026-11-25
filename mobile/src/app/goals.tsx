// Цели и копилка: пополнить цель или завести новую. В ВТБ — накопительный счёт для 14–25 лет.
import { useState } from 'react'
import { StyleSheet, View } from 'react-native'

import { errorText } from '@/api/client'
import * as bank from '@/bank'
import { Field, Label } from '@/components/forms'
import { SheetScreen } from '@/components/sheet-screen'
import { Icon } from '@/components/ui/icon'
import { Button, Progress } from '@/components/ui/kit'
import { PressableScale } from '@/components/ui/pressable-scale'
import { T } from '@/components/ui/text'
import { fmtRate, FLEX_RATE, income, MAX_TERM_RATE, TERMS, type DepositKind } from '@/engine/deposits'
import { rub } from '@/engine/format'
import { useAccount } from '@/store/app-store'
import { useUi } from '@/store/ui-store'
import { fonts, gradients } from '@/theme/tokens'
import { alpha, useTheme } from '@/theme/use-theme'
import { Enter } from '@/components/ui/enter'
import { emotionFor } from '@/components/snezha'
import { getAccount } from '@/store/app-store'

export default function Goals() {
  const { c } = useTheme()
  const acc = useAccount()
  const [title, setTitle] = useState('')
  const [target, setTarget] = useState('')
  const [kind, setKind] = useState<DepositKind>('flex')
  const [months, setMonths] = useState(6)
  const [parent, setParent] = useState(false)
  // Нет целей — сразу конструктор; есть — список и кнопка «Новая цель»
  const [creating, setCreating] = useState((acc?.goals.length ?? 0) === 0)
  if (!acc) return null
  const ui = useUi.getState()

  const put = async (goalId: string, amount: number) => {
    try {
      const before = acc.goals.find((g) => g.id === goalId)
      const r = await bank.deposit(goalId, amount)
      const goal = getAccount()?.goals.find((g) => g.id === goalId)
      // Цель собрана — Снежа празднует; просто пополнение — радуется (если не прыгает над XP)
      if (goal && before && before.saved < before.target && goal.saved >= goal.target) ui.notify(`Цель «${goal.title}» собрана!`, emotionFor('goal_reached'))
      else ui.notify(r.message, r.gained > 0 ? undefined : emotionFor('goal_deposit'))
      ui.celebrateXp(r.gained)
    } catch (e) {
      ui.fail(e instanceof Error && !('status' in e) ? e.message : errorText(e))
    }
  }

  const take = async (goalId: string, amount: number) => {
    try {
      const r = await bank.withdraw(goalId, amount)
      ui.notify(r.message)
    } catch (e) {
      ui.fail(e instanceof Error && !('status' in e) ? e.message : errorText(e))
    }
  }

  const confirm = async (goalId: string) => {
    try {
      ui.notify((await bank.confirmWithdraw(goalId)).message)
    } catch (e) {
      ui.fail(e instanceof Error && !('status' in e) ? e.message : errorText(e))
    }
  }

  const termRate = TERMS.find((t) => t.months === months)?.rate ?? 12.9
  const sample = Number(target) > 0 ? Number(target) : 10000
  const preview = income(sample, kind, kind === 'flex' ? FLEX_RATE : termRate, months)

  const create = async () => {
    if (!title.trim() || !(Number(target) > 0)) return
    try {
      await bank.createGoal(title.trim(), Number(target), kind, kind === 'term' ? months : undefined, parent)
      setTitle('')
      setTarget('')
      setParent(false)
      setCreating(false)
    } catch (e) {
      ui.fail(errorText(e))
    }
  }

  return (
    <SheetScreen title={creating ? 'Новая цель' : 'Копилка'} icon="piggy" iconColor={c.sky} onBack={creating && acc.goals.length > 0 ? () => setCreating(false) : undefined}>
      {!creating ? <Button title="Новая цель" icon="plus" small onPress={() => setCreating(true)} style={{ alignSelf: 'flex-start' }} /> : null}
      {!creating ? (
      <View style={{ gap: 12, marginTop: 10 }}>
        {acc.goals.map((g, i) => {
          const pct = Math.min(1, g.saved / g.target)
          return (
            <Enter key={g.id} style={[styles.goal, { backgroundColor: c.page }]}>
              <View style={styles.goalHead}>
                <T variant="title">{g.title}</T>
                <T variant="small" muted>
                  {Math.round(pct * 100)}%
                </T>
              </View>
              <T variant="h3" style={{ marginTop: 4, fontVariant: ['tabular-nums'] }}>
                {rub(g.saved)}{' '}
                <T variant="small" muted>
                  из {rub(g.target)}
                </T>
              </T>
              <View style={{ marginTop: 10 }}>
                <Progress value={pct} gradient={gradients.logo} height={10} track={c.surface} />
              </View>
              <View style={[styles.goalHead, { marginTop: 8 }]}>
                <T variant="caption" muted>
                  {g.kind === 'term' ? `Вклад на ${g.term_months} мес.` : 'Свободная копилка'} · {fmtRate(g.rate ?? FLEX_RATE)} годовых{g.parent_confirm ? ' · снятие с подтверждением родителя' : ''}
                </T>
                {g.saved > 0 ? (
                  <T variant="caption" color={c.ok} style={{ fontFamily: fonts.bold }}>
                    +{rub(income(g.saved, g.kind ?? 'flex', g.rate ?? FLEX_RATE, g.term_months).value)} {income(g.saved, g.kind ?? 'flex', g.rate ?? FLEX_RATE, g.term_months).label}
                  </T>
                ) : null}
              </View>
              <View style={styles.chips}>
                {[100, 500, 1000].map((a) => (
                  <PressableScale key={a} haptic onPress={() => put(g.id, a)} style={[styles.chip, { backgroundColor: alpha(c.brand, 0.1) }]}>
                    <Icon name="plus" size={14} color={c.brand} strokeWidth={2.6} />
                    <T variant="small" color={c.brand} style={{ fontFamily: fonts.bold }}>
                      {rub(a)}
                    </T>
                  </PressableScale>
                ))}
                {g.pending_withdraw ? (
                  <PressableScale haptic onPress={() => confirm(g.id)} style={[styles.chip, { backgroundColor: alpha(c.brand, 0.12) }]}>
                    <T variant="small" style={{ fontFamily: fonts.bold }}>
                      Ждёт родителя: {rub(g.pending_withdraw)} · «Родитель подтвердил» (демо)
                    </T>
                  </PressableScale>
                ) : g.kind !== 'term' && g.saved > 0 ? (
                  <PressableScale haptic onPress={() => take(g.id, Math.min(500, g.saved))} style={[styles.chip, { borderWidth: 1, borderColor: c.line }]}>
                    <T variant="small" style={{ fontFamily: fonts.bold }}>
                      Снять {rub(Math.min(500, g.saved))}
                    </T>
                  </PressableScale>
                ) : null}
              </View>
              {g.kind === 'term' ? (
                <T variant="caption" muted style={{ marginTop: 8 }}>
                  Деньги вернутся на карту в конце срока
                </T>
              ) : null}
            </Enter>
          )
        })}
      </View>
      ) : (
      <>
      <View style={styles.form}>
        <Field value={title} onChangeText={setTitle} placeholder="На что копим?" style={{ flex: 1 }} />
        <Field value={target} onChangeText={(t) => setTarget(t.replace(/\D/g, ''))} placeholder="Сумма" keyboardType="number-pad" style={{ width: 120 }} />
      </View>
      <View style={styles.kinds}>
        {([
          ['flex', 'Свободная копилка', `${fmtRate(FLEX_RATE)} годовых`, 'Снимайте в любой момент'],
          ['term', 'Вклад на срок', `до ${fmtRate(MAX_TERM_RATE)} годовых`, 'Деньги лежат до конца срока'],
        ] as const).map(([k, name, rate, hint]) => (
          <PressableScale
            key={k}
            haptic
            onPress={() => setKind(k)}
            style={[styles.kind, { borderColor: kind === k ? c.brand : c.line, backgroundColor: kind === k ? c.brandSoft : 'transparent' }]}
          >
            <T variant="title">{name}</T>
            <T variant="h3" color={c.brand}>
              {rate}
            </T>
            <T variant="caption" muted>
              {hint}
            </T>
          </PressableScale>
        ))}
      </View>
      {kind === 'term' ? (
        <View style={styles.terms}>
          {TERMS.map((t) => (
            <PressableScale
              key={t.months}
              haptic
              onPress={() => setMonths(t.months)}
              style={[styles.chip, { borderWidth: 1, borderColor: months === t.months ? c.brand : c.line, backgroundColor: months === t.months ? c.brandSoft : 'transparent' }]}
            >
              <T variant="small" color={months === t.months ? c.brand : c.ink} style={{ fontFamily: fonts.bold }}>
                {t.months} мес. · {fmtRate(t.rate)}
              </T>
            </PressableScale>
          ))}
        </View>
      ) : null}
      <PressableScale haptic onPress={() => setParent(!parent)} style={[styles.parent, { borderColor: parent ? c.brand : c.line }]}>
        <Icon name={parent ? 'check' : 'user'} size={18} color={parent ? c.brand : c.muted} strokeWidth={2.4} />
        <View style={{ flex: 1 }}>
          <T variant="title">Подтверждение родителя</T>
          <T variant="caption" muted>
            Снимать деньги можно только после подтверждения мамы или папы. Необязательно.
          </T>
        </View>
      </PressableScale>
      <T variant="caption" muted style={{ marginTop: 10 }}>
        С {rub(sample)} получится примерно <T variant="caption" color={c.ok}>+{rub(preview.value)}</T> {preview.label}.
      </T>
      <Button title="Добавить цель" icon="plus" onPress={create} disabled={!title.trim() || !(Number(target) > 0)} style={{ marginTop: 10 }} />
      <T variant="caption" muted style={{ marginTop: 12 }}>
        Ставки — по данным банков России на ноябрь 2026 (ключевая ставка Банка России 14%). С 14 лет вклад можно открыть самостоятельно, по паспорту.
      </T>
      </>
      )}
    </SheetScreen>
  )
}

const styles = StyleSheet.create({
  goal: { borderRadius: 22, padding: 16 },
  goalHead: { flexDirection: 'row', justifyContent: 'space-between' },
  chips: { flexDirection: 'row', gap: 8, marginTop: 12 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 4, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 7 },
  form: { flexDirection: 'row', gap: 8 },
  kinds: { flexDirection: 'row', gap: 8, marginTop: 12 },
  kind: { flex: 1, borderWidth: 2, borderRadius: 18, padding: 12, gap: 2 },
  terms: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 },
  parent: { flexDirection: 'row', alignItems: 'center', gap: 10, borderWidth: 1.5, borderRadius: 16, padding: 12, marginTop: 12 },
})
