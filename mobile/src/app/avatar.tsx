// Мой аватар: сначала пол, затем кожа и глаза — они открыты сразу; причёски, цвет волос и одежда открываются за уроки,
// квест, «Безопасный выход» и уровни. Без сети всё считается на телефоне, на стенде сервер ещё раз проверяет выбор (C66).
// То же на сайте — frontend/src/components/AvatarModal.tsx.
import { LinearGradient } from 'expo-linear-gradient'
import { router } from 'expo-router'
import { useEffect, useState, type ReactNode } from 'react'
import { StyleSheet, View, useWindowDimensions } from 'react-native'

import { errorText } from '@/api/client'
import { getAvatar, saveAvatar } from '@/bank'
import { AvatarView } from '@/components/avatar-view'
import { SheetScreen } from '@/components/sheet-screen'
import { Icon } from '@/components/ui/icon'
import { Button } from '@/components/ui/kit'
import { PressableScale } from '@/components/ui/pressable-scale'
import { T } from '@/components/ui/text'
import { SnezhaLoaderInline } from '@/components/snezha'
import { defaultAvatar, fits, isCustomAvatar, unlockHint, type AvatarCategory, type AvatarItem, type AvatarSelection, type AvatarState } from '@/engine/avatar'
import { LESSONS } from '@/engine/content'
import { useUi } from '@/store/ui-store'
import { fonts } from '@/theme/tokens'
import { useTheme } from '@/theme/use-theme'

const PAD = 20 // поля шторки по бокам
const GAP = 10

export default function AvatarScreen() {
  const { c } = useTheme()
  const { width } = useWindowDimensions()
  const [state, setState] = useState<AvatarState | null>(null)
  const [draft, setDraft] = useState<AvatarSelection | null>(null)
  const [step, setStep] = useState<'gender' | 'edit'>('edit')
  const [hints, setHints] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getAvatar()
      .then((s) => {
        setState(s)
        setDraft(s.selected)
        setStep(isCustomAvatar(s) ? 'edit' : 'gender') // пол выбирают первым, пока аватар не настраивали
      })
      .catch((e) => setError(errorText(e)))
  }, [])

  if (!state || !draft) {
    return (
      <SheetScreen title="Мой аватар">
        {error ? <T muted>{error}</T> : <SnezhaLoaderInline text="Загружаем аватар…" />}
      </SheetScreen>
    )
  }

  const unlocked = new Set(state.unlocked)
  const gender = draft.gender ?? 'female'
  const cat = (id: string) => state.categories.find((x) => x.id === id)
  const own = state.categories.flatMap((x) => x.items).filter((i) => fits(i, gender))
  const changed = Object.keys(draft).some((k) => draft[k] !== state.selected[k])
  const tile = Math.floor((Math.min(width, 520) - PAD * 2 - GAP * 3) / 4)

  // Сменили пол — причёска и одежда этого пола: прежняя, если подходит, иначе первая открытая
  const withGender = (g: string): AvatarSelection => {
    const next: AvatarSelection = { ...draft, gender: g }
    for (const x of state.categories) {
      const current = x.items.find((i) => i.id === next[x.id])
      if (current && fits(current, g)) continue
      const first = x.items.find((i) => fits(i, g) && unlocked.has(i.id))
      if (first) next[x.id] = first.id
    }
    return next
  }

  const pick = (x: AvatarCategory, item: AvatarItem) => {
    if (!unlocked.has(item.id)) {
      setHints({ ...hints, [x.id]: `«${item.title}». ${unlockHint(item, LESSONS)}` })
      return
    }
    setHints({ ...hints, [x.id]: '' })
    setDraft(x.id === 'gender' ? withGender(item.id) : { ...draft, [x.id]: item.id })
  }

  const save = async () => {
    setSaving(true)
    setError(null)
    try {
      await saveAvatar(draft)
      useUi.getState().notify('Аватар сохранён')
      router.back()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setSaving(false)
    }
  }

  if (step === 'gender') {
    const card = Math.floor((Math.min(width, 520) - PAD * 2 - 12) / 2)
    return (
      <SheetScreen title="Мой аватар">
        <T muted>Сначала выбери, кто ты. Цвет кожи и глаз можно поменять сразу, причёски и одежда откроются за уроки, квест и уровни.</T>
        <View style={styles.genderRow}>
          {(cat('gender')?.items ?? []).map((g) => {
            const look = { ...defaultAvatar(g.id), skin: draft.skin, eyes: draft.eyes }
            return (
              <PressableScale
                key={g.id}
                onPress={() => {
                  setDraft(look)
                  setStep('edit')
                }}
                style={[styles.genderCard, { width: card, borderColor: c.line, backgroundColor: c.surface }]}
                accessibilityLabel={g.title}
              >
                <AvatarView selected={look} view="full" size={Math.round(card * 1.6)} radius={18} />
                <T variant="title" style={{ marginTop: 10 }}>
                  {g.title}
                </T>
              </PressableScale>
            )
          })}
        </View>
      </SheetScreen>
    )
  }

  const swatches = (id: string) => {
    const x = cat(id)
    if (!x) return null
    return (
      <Section title={x.title} hint={hints[id]}>
        <View style={styles.swatches}>
          {x.items.map((item) => {
            const open = unlocked.has(item.id)
            const on = draft[id] === item.id
            return (
              <PressableScale
                key={item.id}
                onPress={() => pick(x, item)}
                accessibilityLabel={open ? item.title : `${item.title}. ${unlockHint(item, LESSONS)}`}
                accessibilityState={{ selected: on, disabled: !open }}
                style={[styles.swatchRing, { borderColor: on ? c.brand : 'transparent' }]}
              >
                <View style={[styles.swatch, { backgroundColor: item.swatch ?? '#8a5a3c' }]}>
                  {item.swatch ? null : (
                    <LinearGradient colors={['#6b3a1f', '#b2481c', '#d6b06a']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={StyleSheet.absoluteFill} />
                  )}
                  {open ? null : (
                    <View style={styles.lockDot}>
                      <Icon name="lock" size={11} color="#fff" />
                    </View>
                  )}
                </View>
              </PressableScale>
            )
          })}
        </View>
      </Section>
    )
  }

  const tiles = (id: string, view: 'bust' | 'full') => {
    const x = cat(id)
    if (!x) return null
    return (
      <Section title={x.title} hint={hints[id]}>
        <View style={styles.tiles}>
          {x.items.filter((i) => fits(i, gender)).map((item) => {
            const open = unlocked.has(item.id)
            const on = draft[id] === item.id
            return (
              <PressableScale
                key={item.id}
                onPress={() => pick(x, item)}
                accessibilityLabel={open ? item.title : `${item.title}. ${unlockHint(item, LESSONS)}`}
                accessibilityState={{ selected: on, disabled: !open }}
                style={[styles.tile, { width: tile, borderColor: on ? c.brand : c.line, backgroundColor: on ? c.brandSoft : c.surface }]}
              >
                <View style={{ alignItems: 'center' }}>
                  <AvatarView selected={{ ...draft, [id]: item.id }} view={view} size={view === 'bust' ? tile - 12 : 110} radius={10} dim={!open} />
                  {open ? null : (
                    <View style={[styles.lockDot, styles.lockCorner]}>
                      <Icon name="lock" size={11} color="#fff" />
                    </View>
                  )}
                </View>
                <T variant="caption" numberOfLines={2} style={{ fontFamily: fonts.semibold, marginTop: 4 }}>
                  {item.title}
                </T>
              </PressableScale>
            )
          })}
        </View>
      </Section>
    )
  }

  const footer = (
    <View style={styles.footer}>
      <AvatarView selected={draft} size={44} radius={22} />
      <View style={{ flex: 1 }}>
        <Button title={saving ? 'Сохраняем…' : 'Сохранить'} onPress={save} disabled={!changed || saving} loading={saving} />
      </View>
    </View>
  )

  return (
    <SheetScreen title="Мой аватар" footer={footer}>
      <View style={{ alignItems: 'center' }}>
        <AvatarView selected={draft} view="full" size={300} radius={24} />
      </View>
      <View style={[styles.note, { backgroundColor: c.brandSoft }]}>
        <T variant="small">
          <T variant="small" style={{ fontFamily: fonts.bold }}>
            Снежа:{' '}
          </T>
          открыто {own.filter((i) => unlocked.has(i.id)).length} из {own.length}. Причёски, цвета волос и одежда открываются за уроки, квест и уровни.
        </T>
      </View>
      {error ? (
        <T variant="small" color={c.riskHigh} style={{ marginTop: 10 }}>
          {error}
        </T>
      ) : null}

      <Section title="Пол">
        <View style={[styles.segment, { backgroundColor: c.page }]}>
          {(cat('gender')?.items ?? []).map((g) => (
            <PressableScale
              key={g.id}
              onPress={() => pick(cat('gender')!, g)}
              accessibilityState={{ selected: gender === g.id }}
              style={[styles.segmentItem, gender === g.id ? { backgroundColor: c.surface } : null]}
            >
              <T variant="small" style={{ fontFamily: fonts.semibold }} color={gender === g.id ? c.ink : c.muted}>
                {g.title}
              </T>
            </PressableScale>
          ))}
        </View>
      </Section>
      {swatches('skin')}
      {swatches('eyes')}
      {tiles('hair', 'bust')}
      {swatches('hair_color')}
      {tiles('outfit', 'full')}
    </SheetScreen>
  )
}

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  const { c } = useTheme()
  return (
    <View style={{ marginTop: 22 }}>
      <T variant="h3">{title}</T>
      <View style={{ marginTop: 10 }}>{children}</View>
      {hint ? (
        <View style={styles.hint}>
          <Icon name="lock" size={12} color={c.muted} />
          <T variant="caption" muted style={{ flex: 1 }}>
            {hint}
          </T>
        </View>
      ) : null}
    </View>
  )
}

const styles = StyleSheet.create({
  genderRow: { flexDirection: 'row', gap: 12, marginTop: 18 },
  genderCard: { borderWidth: 2, borderRadius: 26, padding: 8, alignItems: 'center' },
  note: { borderRadius: 16, padding: 12, marginTop: 14 },
  segment: { flexDirection: 'row', alignSelf: 'flex-start', borderRadius: 16, padding: 4 },
  segmentItem: { borderRadius: 12, paddingHorizontal: 16, paddingVertical: 9 },
  swatches: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  swatchRing: { borderWidth: 2.5, borderRadius: 26, padding: 2 },
  swatch: { width: 38, height: 38, borderRadius: 19, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' },
  lockDot: { width: 20, height: 20, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.65)', alignItems: 'center', justifyContent: 'center' },
  lockCorner: { position: 'absolute', right: 4, top: 4 },
  tiles: { flexDirection: 'row', flexWrap: 'wrap', gap: GAP },
  tile: { borderWidth: 1.5, borderRadius: 16, padding: 5 },
  hint: { flexDirection: 'row', alignItems: 'flex-start', gap: 6, marginTop: 8 },
  footer: { flexDirection: 'row', alignItems: 'center', gap: 12 },
})
