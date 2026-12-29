'use client'

import dynamic from 'next/dynamic'
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType
} from 'react'
import { Header } from '@/components/header/header'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  getGraphVisualization,
  type GraphVisualizationResponse
} from '@/services/archive-gpt'
import { Loader2 } from 'lucide-react'
import { toast } from 'sonner'

const ForceGraph2D = dynamic(() => import('react-force-graph-2d'), {
  ssr: false
}) as ComponentType<any>

const DEFAULT_LIMIT = 1200
const GRAPH_EDGE_LIMIT = 700
const MIN_GRAPH_HEIGHT = 520

type ForceNode = {
  id: string
  name: string
  type: string
}

type ForceLink = {
  source: string
  target: string
  relationType: string
  objectName: string
  subjectName: string
  sources: string[]
}

const NODE_TYPE_COLORS: Record<string, string> = {
  human: '#0ea5e9',
  place: '#f97316',
  organization: '#16a34a',
  document: '#a855f7',
  status: '#dc2626',
  entity: '#334155'
}

function shortLabel(value: string, limit = 20): string {
  if (!value) return ''
  if (value.length <= limit) return value
  return `${value.slice(0, limit - 1)}…`
}

function nodeColor(type: string): string {
  const normalized = String(type || 'entity').trim().toLowerCase()
  return NODE_TYPE_COLORS[normalized] || NODE_TYPE_COLORS.entity
}

export default function MapPage(): React.JSX.Element {
  const [search, setSearch] = useState('')
  const [entityName, setEntityName] = useState('')
  const [relationType, setRelationType] = useState('')
  const [viewMode, setViewMode] = useState<'graph' | 'table'>('graph')

  const [payload, setPayload] = useState<GraphVisualizationResponse | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const graphRef = useRef<any>(null)
  const graphContainerRef = useRef<HTMLDivElement | null>(null)
  const [graphSize, setGraphSize] = useState({ width: 1200, height: MIN_GRAPH_HEIGHT })

  const relationOptions = useMemo(() => {
    const set = new Set<string>()
    payload?.edges.forEach((edge) => {
      if (edge.relation_type) set.add(edge.relation_type)
    })
    return [...set].sort((a, b) => a.localeCompare(b))
  }, [payload])

  const forceGraphData = useMemo(() => {
    if (!payload) {
      return {
        nodes: [] as ForceNode[],
        links: [] as ForceLink[],
        isTrimmed: false
      }
    }

    const limitedEdges = payload.edges.slice(0, GRAPH_EDGE_LIMIT)
    const nodeById = new Map<string, ForceNode>()

    payload.nodes.forEach((node) => {
      nodeById.set(node.id, {
        id: node.id,
        name: node.label || node.id,
        type: node.type || 'entity'
      })
    })

    const links: ForceLink[] = []
    limitedEdges.forEach((edge) => {
      if (!nodeById.has(edge.source)) {
        nodeById.set(edge.source, {
          id: edge.source,
          name: edge.object_name || edge.source,
          type: edge.object_type || 'entity'
        })
      }
      if (!nodeById.has(edge.target)) {
        nodeById.set(edge.target, {
          id: edge.target,
          name: edge.subject_name || edge.target,
          type: edge.subject_type || 'entity'
        })
      }

      links.push({
        source: edge.source,
        target: edge.target,
        relationType: edge.relation_type,
        objectName: edge.object_name,
        subjectName: edge.subject_name,
        sources: edge.sources
      })
    })

    return {
      nodes: [...nodeById.values()],
      links,
      isTrimmed: payload.edges.length > GRAPH_EDGE_LIMIT
    }
  }, [payload])

  const shouldDrawNodeLabels = forceGraphData.nodes.length <= 150

  const drawNode = useCallback(
    (node: any, ctx: CanvasRenderingContext2D, globalScale: number) => {
      const x = typeof node.x === 'number' ? node.x : 0
      const y = typeof node.y === 'number' ? node.y : 0
      const radius = 5.5

      ctx.beginPath()
      ctx.arc(x, y, radius, 0, 2 * Math.PI, false)
      ctx.fillStyle = nodeColor(String(node.type || 'entity'))
      ctx.fill()

      ctx.strokeStyle = '#ffffff'
      ctx.lineWidth = 1.4
      ctx.stroke()

      if (!shouldDrawNodeLabels) {
        return
      }

      const label = shortLabel(String(node.name || node.id), 24)
      const fontSize = Math.max(8, 12 / Math.max(globalScale, 1))
      ctx.font = `${fontSize}px ui-sans-serif, system-ui, -apple-system`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'top'
      ctx.fillStyle = '#0f172a'
      ctx.fillText(label, x, y + radius + 2)
    },
    [shouldDrawNodeLabels]
  )

  useEffect(() => {
    const element = graphContainerRef.current
    if (!element) {
      return
    }

    const syncSize = () => {
      const width = Math.max(320, Math.floor(element.clientWidth))
      const height = Math.max(MIN_GRAPH_HEIGHT, Math.floor(element.clientHeight))
      setGraphSize({ width, height })
    }

    syncSize()
    const observer = new ResizeObserver(() => syncSize())
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    if (viewMode !== 'graph') {
      return
    }
    if (forceGraphData.nodes.length === 0) {
      return
    }

    const timeoutId = window.setTimeout(() => {
      if (graphRef.current?.zoomToFit) {
        graphRef.current.zoomToFit(500, 50)
      }
    }, 350)

    return () => window.clearTimeout(timeoutId)
  }, [
    forceGraphData.links.length,
    forceGraphData.nodes.length,
    graphSize.height,
    graphSize.width,
    viewMode
  ])

  const loadGraph = useCallback(async () => {
    setIsLoading(true)
    try {
      const data = await getGraphVisualization({
        limit: DEFAULT_LIMIT,
        search: search.trim(),
        entity_name: entityName.trim(),
        relation_type: relationType.trim()
      })
      setPayload(data)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Не удалось загрузить граф.'
      toast.error(message)
    } finally {
      setIsLoading(false)
    }
  }, [entityName, relationType, search])

  useEffect(() => {
    void loadGraph()
  }, [loadGraph])

  return (
    <div className="bg-background text-foreground flex h-dvh min-h-0 flex-col overflow-hidden">
      <Header showSidebarToggle={false} />

      <div className="mx-auto flex w-full max-w-7xl min-h-0 flex-1 flex-col gap-4 px-4 py-4 md:px-6">
        <section className="border-border bg-card rounded-2xl border p-4 shadow-sm">
          <div className="grid grid-cols-1 gap-2 md:grid-cols-4">
            <Input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Общий фильтр"
            />
            <Input
              value={entityName}
              onChange={(event) => setEntityName(event.target.value)}
              placeholder="Object или Subject"
            />
            <Input
              value={relationType}
              onChange={(event) => setRelationType(event.target.value)}
              placeholder="Relation type"
              list="map-relation-types"
            />
            <div className="flex gap-2">
              <Button className="flex-1" onClick={() => void loadGraph()} disabled={isLoading}>
                {isLoading ? (
                  <>
                    <Loader2 className="mr-2 size-4 animate-spin" />
                    Загрузка
                  </>
                ) : (
                  'Применить'
                )}
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setSearch('')
                  setEntityName('')
                  setRelationType('')
                }}
              >
                Сброс
              </Button>
            </div>
          </div>

          <datalist id="map-relation-types">
            {relationOptions.map((item) => (
              <option key={item} value={item} />
            ))}
          </datalist>

          <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
            <span className="rounded-full border px-2 py-1">Nodes: {payload?.nodes.length ?? 0}</span>
            <span className="rounded-full border px-2 py-1">Edges: {payload?.edges.length ?? 0}</span>
            <span className="rounded-full border px-2 py-1">
              Total matched: {payload?.total_edges ?? 0}
            </span>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant={viewMode === 'graph' ? 'default' : 'outline'}
              onClick={() => setViewMode('graph')}
            >
              Граф
            </Button>
            <Button
              size="sm"
              variant={viewMode === 'table' ? 'default' : 'outline'}
              onClick={() => setViewMode('table')}
            >
              Таблица
            </Button>
            {forceGraphData.isTrimmed ? (
              <span className="text-muted-foreground text-xs">
                Графический режим показывает первые {GRAPH_EDGE_LIMIT} связей
              </span>
            ) : null}
          </div>
        </section>

        <section className="border-border bg-card min-h-0 flex-1 rounded-2xl border p-4 shadow-sm">
          {viewMode === 'graph' ? (
            <div
              ref={graphContainerRef}
              className="h-full min-h-[520px] overflow-hidden rounded-xl border bg-slate-50/40"
            >
              {forceGraphData.nodes.length > 0 ? (
                <ForceGraph2D
                  ref={graphRef}
                  width={graphSize.width}
                  height={graphSize.height}
                  graphData={{
                    nodes: forceGraphData.nodes,
                    links: forceGraphData.links
                  }}
                  backgroundColor="rgba(0,0,0,0)"
                  nodeCanvasObject={drawNode}
                  nodePointerAreaPaint={(node: any, color: string, ctx: CanvasRenderingContext2D) => {
                    const x = typeof node.x === 'number' ? node.x : 0
                    const y = typeof node.y === 'number' ? node.y : 0
                    ctx.fillStyle = color
                    ctx.beginPath()
                    ctx.arc(x, y, 8, 0, 2 * Math.PI, false)
                    ctx.fill()
                  }}
                  nodeLabel={(node: any) => `${node.name} (${node.type})`}
                  linkLabel={(link: any) =>
                    `${link.objectName} -> ${link.relationType} -> ${link.subjectName}`
                  }
                  linkColor={() => '#94a3b8'}
                  linkWidth={1.2}
                  linkDirectionalArrowLength={3.8}
                  linkDirectionalArrowRelPos={1}
                  linkCurvature={0.08}
                  d3AlphaDecay={0.04}
                  d3VelocityDecay={0.35}
                  cooldownTicks={120}
                  onNodeClick={(node: any) => {
                    if (!graphRef.current?.centerAt || !graphRef.current?.zoom) {
                      return
                    }
                    graphRef.current.centerAt(node.x, node.y, 600)
                    graphRef.current.zoom(2.1, 600)
                  }}
                />
              ) : (
                <div className="text-muted-foreground flex h-full min-h-[320px] items-center justify-center text-sm">
                  {isLoading ? 'Загрузка графа...' : 'Нет данных для графической визуализации.'}
                </div>
              )}
            </div>
          ) : (
            <div className="max-h-full overflow-auto">
              <table className="w-full min-w-[780px] table-auto border-collapse text-xs md:text-sm">
                <thead>
                  <tr className="border-b">
                    <th className="px-2 py-2 text-left font-semibold">Object</th>
                    <th className="px-2 py-2 text-left font-semibold">Relation type</th>
                    <th className="px-2 py-2 text-left font-semibold">Subject</th>
                    <th className="px-2 py-2 text-left font-semibold">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {payload?.edges.length ? (
                    payload.edges.map((edge, index) => (
                      <tr
                        key={`${edge.object_name}-${edge.relation_type}-${edge.subject_name}-${index}`}
                        className="border-b align-top"
                      >
                        <td className="px-2 py-2">{edge.object_name}</td>
                        <td className="px-2 py-2">{edge.relation_type}</td>
                        <td className="px-2 py-2">{edge.subject_name}</td>
                        <td className="text-muted-foreground px-2 py-2">
                          {edge.sources.length > 0 ? edge.sources.join(', ') : 'graph-memory'}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td className="text-muted-foreground px-2 py-6 text-center" colSpan={4}>
                        {isLoading ? 'Загрузка...' : 'Нет связей по текущему фильтру.'}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
