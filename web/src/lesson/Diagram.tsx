import { useState } from "react";
import { Background, MarkerType, Position, ReactFlow } from "@xyflow/react";
import type { Diagram, DiagramNode } from "../types";
import "@xyflow/react/dist/style.css";
import "./diagram.css";

export const emptyDiagram: Diagram = { nodes: [], edges: [] };

export function relation(graph: Diagram) {
  const edge = graph.edges[0];
  const label = (id: string) => graph.nodes.find(n => n.id === id)?.label;
  return edge ? `‘${label(edge.source)} → ${label(edge.target)}’ 화살표는 어떤 뜻인가요?` :
    `코드에서 ‘${graph.nodes[0]?.label}’의 역할은 무엇인가요?`;
}

type Props = { graph: Diagram; onChange?: (graph: Diagram) => void };

// 저장에는 React Flow의 선택·측정 상태가 들어가지 않는다.
export function ConceptMap({ graph, onChange }: Props) {
  const { nodes, edges } = graph;
  const [selected, select] = useState("");
  const current = nodes.find(n => n.id === selected) ?? nodes[0];
  const editable = !!onChange;
  const name = (id: string) => nodes.find(n => n.id === id)?.label;
  function patch(id: string, changes: Partial<DiagramNode>) {
    onChange?.({ nodes: nodes.map(n => n.id === id ? { ...n, ...changes } : n), edges });
  }
  function add(shape: DiagramNode["shape"]) {
    const id = crypto.randomUUID();
    const i = nodes.length;
    const node = { id, shape, label: `개념 ${i + 1}`, size: 88, x: 16 + (i % 4) * 146, y: 24 + Math.floor(i / 4) * 160 };
    onChange?.({ nodes: [...nodes, node], edges });
    select(id);
  }
  const targets = nodes.filter(n => n !== current && !edges.some(e => e.source === current.id && e.target === n.id));
  return (
    <div className="concept-map">
      {editable && <>
        <h3>개념 지도 <small className="muted">선택</small></h3>
        <p>예를 들어 ‘변수’와 ‘출력’을 만들고, 출발할 도형을 선택해 화살표를 이어 보세요.</p>
        <div className="actions">
          <button disabled={nodes.length >= 8} onClick={() => add("rectangle")}>▭ 사각형 추가</button>
          <button disabled={nodes.length >= 8} onClick={() => add("circle")}>○ 원 추가</button>
          <small>{nodes.length}/8</small>
        </div>
      </>}
      {current && <>
        <div className="map-scroll">
          <div className="map-board" style={{
            width: editable ? 604 : Math.max(...nodes.map(n => n.x + n.size + 32)),
            height: editable ? 450 : Math.max(...nodes.map(n => n.y + n.size + 40)),
          }}>
            <ReactFlow
              nodes={nodes.map(n => ({
                id: n.id, position: { x: n.x, y: n.y }, data: { label: <span title={n.label}>{n.label}</span> },
                sourcePosition: Position.Right, targetPosition: Position.Left,
                className: editable && n === current ? "map-current" : "",
                style: { fontSize: n.label.length > 10 ? Math.min(14, n.size / 6) : 14, width: n.size, height: n.shape === "circle" ? n.size : n.size * .7,
                  borderRadius: n.shape === "circle" ? "50%" : "8px" },
              }))}
              edges={edges.map(e => ({ ...e, id: e.source + ":" + e.target, type: "smoothstep",
                style: { stroke: "#c2410c", strokeWidth: 2 },
                markerEnd: { type: MarkerType.ArrowClosed, color: "#c2410c" } }))}
              nodesDraggable={editable} nodesConnectable={false} elementsSelectable={false}
              nodesFocusable={false} edgesFocusable={false} deleteKeyCode={null}
              panOnDrag={false} zoomOnScroll={false} zoomOnDoubleClick={false} zoomOnPinch={false}
              preventScrolling={false}
              onNodeClick={(_, node) => select(node.id)}
              onNodesChange={changes => {
                for (const c of changes) {
                  if (c.type === "position" && c.position) {
                    select(c.id);
                    patch(c.id, { x: Math.min(480, Math.max(0, Math.round(c.position.x))),
                      y: Math.min(320, Math.max(0, Math.round(c.position.y))) });
                  }
                }
              }}
            ><Background /></ReactFlow>
          </div>
        </div>
        {editable ? <div className="map-tools">
          <label>출발 도형
            <select value={current.id} onChange={e => select(e.target.value)}>
              {nodes.map((n,i) => <option key={n.id} value={n.id}>{i+1}. {n.label}</option>)}
            </select>
          </label>
          <label>도형 글
            <input key={current.id} defaultValue={current.label} maxLength={24}
              onChange={e => { if (e.target.value.trim()) patch(current.id, {label: e.target.value.trim()}); }}
              onBlur={e => { e.target.value = current.label; }} />
          </label>
          <label>모양
            <select value={current.shape} onChange={e => patch(current.id, {shape: e.target.value === "circle" ? "circle" : "rectangle"})}>
              <option value="rectangle">사각형</option><option value="circle">원</option>
            </select>
          </label>
          <label>화살표 도착
            <select value="" disabled={!targets.length || edges.length >= 12}
              onChange={e => onChange({nodes, edges: [...edges, {source: current.id, target: e.target.value}]})}>
              <option disabled value="">연결할 도형 선택</option>
              {targets.map(n => <option key={n.id} value={n.id}>{nodes.indexOf(n)+1}. {n.label}</option>)}
            </select>
          </label>
          {(["x", "y", "size"] as const).map((key,i) =>
            <label key={key}>{["가로 위치", "세로 위치", "크기"][i]}
              <input type="range" min={i === 2 ? 64 : 0} max={[480,320,120][i]} value={current[key]}
                onChange={e => patch(current.id, {[key]: Number(e.target.value)})} />
            </label>)}
          <button onClick={() => onChange({nodes: nodes.filter(n => n !== current),
            edges: edges.filter(e => e.source !== current.id && e.target !== current.id)})}>선택 도형 삭제</button>
        </div> : <p>{nodes.map(n => n.label).join(" · ")}</p>}
        {edges.map((e,i) => <div className="actions" key={e.source+":"+e.target}>
          <span>{name(e.source)} → {name(e.target)}</span>
          {editable && <button onClick={() => onChange({ nodes, edges: edges.filter((_,j) => j !== i) })}>화살표 삭제</button>}
        </div>)}
      </>}
    </div>
  );
}
