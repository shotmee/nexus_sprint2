// Экран «Вход»: стенд команды (логин и пароль от закрытого стенда, C54) или демо без сети.
// На стенде деньги, скоринг, «Безопасный выход», Снежа и сценарий считает сервер; Щит всегда на телефоне.
import { LinearGradient } from 'expo-linear-gradient'
import { router, useFocusEffect } from 'expo-router'
import { setStatusBarStyle } from 'expo-status-bar'
import { useCallback, useEffect, useState } from 'react'
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import { errorText, normalizeUrl } from '@/api/client'
import { Field, Label } from '@/components/forms'
import { Glow } from '@/components/glow'
import { LogoMark } from '@/components/logo'
import { Enter } from '@/components/ui/enter'
import { emotionFor, playFor, SnezhaMedal } from '@/components/snezha'
import { Icon } from '@/components/ui/icon'
import { Button, TextButton } from '@/components/ui/kit'
import { PressableScale } from '@/components/ui/pressable-scale'
import { T } from '@/components/ui/text'
import { useApp } from '@/store/app-store'
import { chooseOffline, continueStand, resumeStand, standLogin } from '@/store/session'
import { stagger } from '@/theme/motion'
import { fonts } from '@/theme/tokens'
import { alpha, useTheme } from '@/theme/use-theme'

export default function Login() {
  const insets = useSafeAreaInsets()
  const { c, isDark } = useTheme()
  const savedUrl = useApp((s) => s.apiUrl)
  const [url, setUrl] = useState(savedUrl)
  const [showUrl, setShowUrl] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  // «Глаз» в поле пароля — посмотреть, что набрано; после входа поле снова скрыто
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Веб-версия на стенде: вход на сайт уже выполнен — предлагаем продолжить без пароля
  const [already, setAlready] = useState<{ user: string | null } | null>(null)
  const web = Platform.OS === 'web'

  useEffect(() => {
    if (!web) return
    resumeStand().then((user) => user !== undefined && setAlready({ user }))
  }, [web])

  // Экран тёмный в любой теме — значит, статус-бар светлый
  useFocusEffect(
    useCallback(() => {
      setStatusBarStyle('light')
      return () => setStatusBarStyle('auto')
    }, []),
  )

  const canLogin = username.trim().length > 0 && password.length > 0 && url.trim().length > 0 && !busy

  const submit = async () => {
    setBusy(true)
    setError(null)
    try {
      await standLogin(normalizeUrl(url), username, password)
      setPassword('')
      setShowPassword(false)
      router.replace('/welcome')
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  const offline = () => {
    chooseOffline()
    router.replace('/welcome')
  }

  const cardBg = isDark ? '#1b1c27' : '#ffffff'

  return (
    <View style={styles.root}>
      <LinearGradient colors={['#120b2e', '#241562', '#4a2ee0']} start={{ x: 0.2, y: 0 }} end={{ x: 0.8, y: 1 }} style={StyleSheet.absoluteFill} />
      <Glow color="#ff5fa2" size={520} opacity={0.32} style={{ position: 'absolute', top: -200, right: -220 }} />
      <Glow color="#3cc3f0" size={460} opacity={0.22} style={{ position: 'absolute', bottom: -160, left: -200 }} />
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView
          keyboardShouldPersistTaps="handled"
          contentContainerStyle={[styles.scroll, { paddingTop: insets.top + 14, paddingBottom: insets.bottom + 24 }]}
        >
          <View style={styles.header}>
            <LogoMark size={32} />
            <T variant="h3" color="#ffffff" style={{ fontFamily: fonts.extrabold }}>
              Старт
            </T>
          </View>

          <Enter delay={stagger(0)} style={styles.intro}>
            <T style={styles.title}>Как запустить</T>
            <T variant="body" color={alpha('#ffffff', 0.72)} center>
              На стенде команды счёт и проверки живут на сервере, как в настоящем банке. Без сети всё считается на телефоне.
            </T>
          </Enter>

          {already ? (
            <Enter delay={stagger(1)} style={[styles.card, { backgroundColor: cardBg }]}>
              <T variant="h3">Вы уже на стенде</T>
              <T variant="small" muted style={{ marginTop: 4 }}>
                {already.user ? `Вход выполнен: ${already.user}.` : 'Вход на этом стенде не нужен.'} Счёт и проверки — на сервере, Щит — на
                телефоне.
              </T>
              <Button
                kind="gradient"
                title="Продолжить"
                icon="send"
                style={{ marginTop: 14 }}
                onPress={() => {
                  continueStand(already.user)
                  router.replace('/welcome')
                }}
              />
            </Enter>
          ) : null}

          <Enter delay={stagger(1)} style={[styles.card, { backgroundColor: cardBg }, already ? { display: 'none' } : null]}>
            <T variant="h3">Стенд команды</T>
            <T variant="small" muted style={{ marginTop: 4 }}>
              Деньги, перехват, «Безопасный выход», Снежа и сценарий — на сервере. Щит проверяет переписку на телефоне: её текст
              никуда не уходит.
            </T>
            <View style={{ marginTop: 14, gap: 10 }}>
              <View>
                <Label>Логин</Label>
                <Field
                  value={username}
                  onChangeText={setUsername}
                  autoCapitalize="none"
                  autoCorrect={false}
                  autoComplete="username"
                  textContentType="username"
                  placeholder="Логин от стенда"
                  returnKeyType="next"
                />
              </View>
              <View>
                <Label>Пароль</Label>
                <View>
                  <Field
                    value={password}
                    onChangeText={setPassword}
                    secureTextEntry={!showPassword}
                    autoCapitalize="none"
                    autoCorrect={false}
                    autoComplete="password"
                    textContentType="password"
                    placeholder="Пароль от стенда"
                    returnKeyType="go"
                    onSubmitEditing={() => (canLogin ? submit() : undefined)}
                    style={styles.passwordField}
                  />
                  <PressableScale
                    onPress={() => setShowPassword((v) => !v)}
                    style={styles.reveal}
                    accessibilityRole="button"
                    accessibilityLabel={showPassword ? 'Скрыть пароль' : 'Показать пароль'}
                  >
                    <Icon name={showPassword ? 'eyeOff' : 'eye'} size={20} color={c.muted} />
                  </PressableScale>
                </View>
              </View>
              {showUrl ? (
                <View>
                  <Label>Адрес стенда</Label>
                  <Field value={url} onChangeText={setUrl} autoCapitalize="none" autoCorrect={false} keyboardType="url" placeholder="https://…" />
                </View>
              ) : null}
            </View>
            {error ? (
              <View style={[styles.error, { backgroundColor: alpha(c.riskHigh, 0.1) }]}>
                <SnezhaMedal emotion={emotionFor('error')} size={72} bg={alpha(c.riskHigh, 0.12)} playMs={playFor(emotionFor('error'))} />
                <T variant="small" color={c.riskHigh} style={{ fontFamily: fonts.semibold, flex: 1 }}>
                  {error}
                </T>
              </View>
            ) : null}
            <Button kind="gradient" title="Войти на стенд" icon="send" onPress={submit} disabled={!canLogin} loading={busy} style={{ marginTop: 14 }} />
            {web ? null : (
              <TextButton title={showUrl ? 'Скрыть адрес стенда' : `Стенд: ${url.replace(/^https?:\/\//, '')} · изменить`} onPress={() => setShowUrl((v) => !v)} />
            )}
          </Enter>

          <Enter delay={stagger(2)} style={[styles.card, { backgroundColor: cardBg }]}>
            <T variant="h3">Демо без сети</T>
            <T variant="small" muted style={{ marginTop: 4 }}>
              Скоринг, Щит, сценарии и «Безопасный выход» считаются прямо на телефоне. Интернет не нужен.
            </T>
            <Button kind="ghost" title="Играть без сети" icon="shield" onPress={offline} style={{ marginTop: 14 }} />
          </Enter>

          <T variant="caption" color={alpha('#ffffff', 0.55)} center style={{ marginTop: 16, paddingHorizontal: 12 }}>
            {web
              ? 'Пароль не сохраняется. Вход на стенд действует 12 часов или до «Выйти». Данные синтетические. Это не юридическая консультация.'
              : 'Пароль не сохраняется на телефоне, вход живёт до закрытия приложения. Данные синтетические. Это не юридическая консультация.'}
          </T>
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  )
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#120b2e' },
  scroll: { paddingHorizontal: 20 },
  header: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 2 },
  intro: { marginTop: 22, marginBottom: 6, alignItems: 'center', gap: 8, paddingHorizontal: 8 },
  title: { fontFamily: fonts.display, fontSize: 32, lineHeight: 38, color: '#ffffff', textAlign: 'center' },
  card: {
    marginTop: 14,
    borderRadius: 28,
    padding: 20,
    shadowColor: '#000000',
    shadowOpacity: 0.3,
    shadowRadius: 24,
    shadowOffset: { width: 0, height: 14 },
    elevation: 10,
  },
  error: { marginTop: 12, borderRadius: 14, padding: 12, flexDirection: 'row', alignItems: 'center', gap: 12 },
  passwordField: { paddingRight: 52 },
  reveal: { position: 'absolute', top: 0, right: 4, bottom: 0, width: 44, alignItems: 'center', justifyContent: 'center' },
})
