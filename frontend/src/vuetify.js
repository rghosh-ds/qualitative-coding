import 'vuetify/styles'
import { createVuetify } from 'vuetify'

export const vuetify = createVuetify({
  theme: {
    defaultTheme: 'dark',
    themes: {
      dark: {
        dark: true,
        colors: {
          background: '#0B0F19',
          surface: '#0F172A',
          primary: '#22D3EE',
          secondary: '#A78BFA',
          error: '#FB7185',
          info: '#38BDF8',
          success: '#34D399',
          warning: '#FBBF24',
        },
      },
    },
  },
  defaults: {
    global: {
      // Use Inter everywhere (loaded in main.js). If missing, fall back to system UI fonts.
      font: {
        family: "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, 'Apple Color Emoji', 'Segoe UI Emoji'",
      },
    },
  },
})
