<template>
  <div ref="el" class="run-plot" />
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Plotly from 'plotly.js-dist-min'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  points: { type: Array, default: null },
  height: { type: Number, default: 420 },
})

const el = ref(null)

const plotData = computed(() => {
  // Prefer true 2D points if available.
  const pts = Array.isArray(props.points) && props.points.length ? props.points : null

  const xs = []
  const ys = []
  const colors = []
  const hover = []

  if (pts) {
    // x/y from backend UMAP
    const byIndex = new Map((props.rows || []).map((r) => [Number(r.doc_index), r]))
    for (const p of pts) {
      const docIndex = Number(p.doc_index)
      const topic = Number(p.topic)
      const x = Number(p.x)
      const y = Number(p.y)
      if (!Number.isFinite(docIndex) || !Number.isFinite(topic) || !Number.isFinite(x) || !Number.isFinite(y)) continue

      xs.push(x)
      ys.push(y)
      colors.push(topic)

      const r = byIndex.get(docIndex)
      const name = r?.topic_name ? ` — ${r.topic_name}` : ''
      const prob = r?.probability != null ? `p=${Number(r.probability).toFixed(3)}` : ''
      const txt = r?.text ? `<br>${String(r.text).replace(/</g, '&lt;')}` : ''
      hover.push(`doc ${docIndex}<br>topic ${topic}${name}${prob ? `<br>${prob}` : ''}${txt}`)
    }

    return { xs, ys, colors, hover, mode: 'umap' }
  }

  // Fallback: doc index vs topic id
  const rows = props.rows || []
  for (const r of rows) {
    const docIndex = Number(r.doc_index)
    const topic = Number(r.topic)
    const jitter = ((docIndex % 17) - 8) * 0.03
    xs.push(docIndex)
    ys.push(topic + jitter)
    colors.push(topic)

    const name = r.topic_name ? ` — ${r.topic_name}` : ''
    const prob = r.probability != null ? `p=${Number(r.probability).toFixed(3)}` : ''
    const txt = r.text ? `<br>${String(r.text).replace(/</g, '&lt;')}` : ''
    hover.push(`doc ${docIndex}<br>topic ${topic}${name}${prob ? `<br>${prob}` : ''}${txt}`)
  }

  return { xs, ys, colors, hover, mode: 'fallback' }
})

async function render() {
  if (!el.value) return

  const { xs, ys, colors, hover, mode } = plotData.value

  const data = [
    {
      type: 'scattergl',
      mode: 'markers',
      x: xs,
      y: ys,
      text: hover,
      hoverinfo: 'text',
      marker: {
        size: 7,
        color: colors,
        colorscale: 'Turbo',
        opacity: 0.85,
      },
    },
  ]

  const layout = {
    height: props.height,
    margin: { l: 50, r: 10, t: 25, b: 45 },
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    xaxis: {
      title: mode === 'umap' ? 'UMAP-1' : 'Document index',
      gridcolor: 'rgba(148,163,184,0.12)',
      zerolinecolor: 'rgba(148,163,184,0.2)',
    },
    yaxis: {
      title: mode === 'umap' ? 'UMAP-2' : 'Topic',
      gridcolor: 'rgba(148,163,184,0.12)',
      zerolinecolor: 'rgba(148,163,184,0.2)',
    },
    font: { color: 'rgba(226,232,240,0.92)' },
  }

  const config = { displayModeBar: false, responsive: true }

  await Plotly.react(el.value, data, layout, config)
}

onMounted(render)
watch(() => [props.rows, props.points], render, { deep: true })

onBeforeUnmount(() => {
  if (el.value) Plotly.purge(el.value)
})
</script>

<style scoped>
.run-plot {
  width: 100%;
}
</style>

