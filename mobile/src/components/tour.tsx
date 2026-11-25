// Упрощённый тур по главной: несколько карточек без подсветки (на сайте тур с подсветкой окошками).
// Флаг «уже показывали» — в памяти телефона (AsyncStorage), у каждого героя свой; на сервер не уходит.
import AsyncStorage from '@react-native-async-storage/async-storage'
import { useEffect, useState } from 'react'
import { Modal, Pressable, StyleSheet, View } from 'react-native'

import { fonts } from '@/theme/tokens'
import { useTheme } from '@/theme/use-theme'

import { Icon } from './ui/icon'
import { emotionFor, playFor, Snezha, SnezhaMedal } from './snezha'
import { Button } from './ui/kit'
import { T } from './ui/text'

const STEPS: { icon: string; title: string; text: string }[] = [
  { icon: 'card', title: 'Ваш счёт', text: 'Сверху баланс карты «Старт». Нажмите на карту, чтобы увидеть историю операций.' },
  { icon: 'send', title: 'Главные действия', text: 'Пополнить, перевести, оплатить. Если деньги пришли от незнакомца, «Старт» остановит перевод и объяснит почему.' },
  { icon: 'lifebuoy', title: 'Я влип', text: 'Если вам уже пришли чужие деньги или угрожают, откройте «Безопасный выход»: план по шагам и черновик обращения в банк.' },
  { icon: 'star', title: 'Истории и уровень', text: 'Короткие уроки про деньги и мошенников приносят очки. За них растёт уровень и открываются новые скины для аватара: загляните в профиль.' },
  { icon: 'piggy', title: 'Копилка', text: 'Поставьте цель и копите на неё, здесь видно, сколько осталось.' },
  { icon: 'eye', title: 'Что видит банк', text: 'Карточка для демонстрации: показывает, как банк оценивает риск операций.' },
  { icon: 'chat', title: 'Снежа — помощница', text: 'Спросите Снежу, если что-то непонятно или пришло странное сообщение. Кнопка со Снежей наверху.' },
]

const key = (personaId: string) => `start-tour-seen:${personaId}`

export function useTourPrompt(personaId: string) {
  const [ask, setAsk] = useState(false)
  useEffect(() => {
    let alive = true
    AsyncStorage.getItem(key(personaId))
      .then((v) => alive && v !== '1' && setAsk(true))
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [personaId])
  const seen = () => {
    setAsk(false)
    AsyncStorage.setItem(key(personaId), '1').catch(() => {})
  }
  return { ask, dismiss: seen, markSeen: seen }
}

/** Приглашение внизу экрана и сам тур — окно с карточками */
export function TourHost({ personaId, open, onOpen, onClose }: { personaId: string; open: boolean; onOpen: () => void; onClose: () => void }) {
  const { c } = useTheme()
  const { ask, markSeen } = useTourPrompt(personaId)
  const [i, setI] = useState(0)
  const step = STEPS[i]
  const last = i === STEPS.length - 1
  const finish = () => {
    markSeen()
    setI(0)
    onClose()
  }

  return (
    <>
      {ask && !open ? (
        <View style={[styles.prompt, { backgroundColor: c.surface, shadowColor: c.shadow }]}>
          {/* Первый вход: Снежа машет (first_visit) — стоит у края карточки и выглядывает над ней */}
          <View style={styles.promptSnezha}>
            <Snezha emotion={emotionFor('first_visit')} crop="bust" height={104} playMs={playFor(emotionFor('first_visit'))} style={{ position: 'absolute', bottom: -12, left: -4 }} />
          </View>
          <View style={{ flex: 1 }}>
            <T variant="title">Привет! Я Снежа</T>
            <T variant="caption" muted>
              Показать, как тут всё устроено? Около минуты
            </T>
          </View>
          <Pressable onPress={markSeen} accessibilityRole="button" style={styles.later}>
            <T variant="bodyStrong" color={c.muted}>
              Позже
            </T>
          </Pressable>
          <Button small title="Показать" onPress={onOpen} />
        </View>
      ) : null}

      <Modal visible={open} transparent animationType="fade" onRequestClose={finish}>
        <View style={styles.backdrop}>
          <View style={[styles.card, { backgroundColor: c.surface }]}>
            {/* Тур ведёт Снежа: первый шаг — машет, в середине — подмигивает, последний — радуется */}
            <SnezhaMedal key={i} emotion={emotionFor(i === 0 ? 'tour_start' : last ? 'tour_end' : 'tour_step')} size={124} bg={c.brandSoft} playMs={playFor(emotionFor(i === 0 ? 'tour_start' : last ? 'tour_end' : 'tour_step'))} />
            <T style={styles.h}>{step.title}</T>
            <T variant="body" muted style={{ marginTop: 8, textAlign: 'center' }}>
              {step.text}
            </T>
            <View style={styles.dots}>
              {STEPS.map((_, k) => (
                <View key={k} style={[styles.dot, { backgroundColor: k === i ? c.brand : c.line, width: k === i ? 18 : 7 }]} />
              ))}
            </View>
            <View style={styles.row}>
              {i > 0 ? <Button small kind="ghost" title="Назад" onPress={() => setI(i - 1)} style={{ flex: 1 }} /> : <Button small kind="ghost" title="Закрыть" onPress={finish} style={{ flex: 1 }} />}
              <Button small title={last ? 'Готово' : 'Дальше'} onPress={() => (last ? finish() : setI(i + 1))} style={{ flex: 1 }} />
            </View>
          </View>
        </View>
      </Modal>
    </>
  )
}

const styles = StyleSheet.create({
  prompt: {
    position: 'absolute',
    left: 14,
    right: 14,
    bottom: 96,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    padding: 12,
    borderRadius: 22,
    shadowOpacity: 0.18,
    shadowRadius: 20,
    shadowOffset: { width: 0, height: 8 },
    elevation: 8,
  },
  promptSnezha: { width: 84, alignSelf: 'stretch' },
  later: { paddingHorizontal: 6, paddingVertical: 8 },
  backdrop: { flex: 1, backgroundColor: 'rgba(14,15,20,0.55)', alignItems: 'center', justifyContent: 'center', padding: 24 },
  card: { width: '100%', maxWidth: 380, borderRadius: 28, padding: 24, alignItems: 'center' },
  cardIcon: { width: 60, height: 60, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  h: { fontFamily: fonts.extrabold, fontSize: 22, lineHeight: 26, marginTop: 14, textAlign: 'center' },
  dots: { flexDirection: 'row', gap: 5, marginTop: 18, alignItems: 'center' },
  dot: { height: 7, borderRadius: 4 },
  row: { flexDirection: 'row', gap: 10, marginTop: 20, alignSelf: 'stretch' },
})
