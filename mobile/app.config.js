// Конфиг приложения — в app.json. Здесь только подпуть веб-версии: со стенда она раздаётся по адресу /app/
// (frontend/Dockerfile.prod собирает её с EXPO_WEB_BASE_URL=/app). APK и Expo Go эту переменную не видят.
module.exports = ({ config }) => {
  const baseUrl = process.env.EXPO_WEB_BASE_URL
  if (!baseUrl) return config
  return { ...config, experiments: { ...config.experiments, baseUrl } }
}
