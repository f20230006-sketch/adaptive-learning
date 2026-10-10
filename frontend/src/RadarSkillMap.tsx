import { useState } from 'react'

type Skill = { id: string; name: string; prerequisites: string[] }
type Progress = { mastery: number; attempts: number }

const pageSize = 6
const center = { x: 400, y: 325 }
const radius = 205

function point(index: number, count: number, distance: number) {
  const angle = -Math.PI / 2 + index * Math.PI * 2 / count
  return {
    x: center.x + Math.cos(angle) * distance,
    y: center.y + Math.sin(angle) * distance,
  }
}

function lines(label: string) {
  const words = label.split(' ')
  if (label.length <= 20 || words.length < 3) return [label]
  const midpoint = Math.ceil(words.length / 2)
  return [words.slice(0, midpoint).join(' '), words.slice(midpoint).join(' ')]
}

export default function RadarSkillMap({
  skills,
  progress,
}: {
  skills: Skill[]
  progress: Record<string, Progress> | undefined
}) {
  const [page, setPage] = useState(0)
  const totalPages = Math.max(1, Math.ceil(skills.length / pageSize))
  const currentPage = Math.min(page, totalPages - 1)
  const visible = skills.slice(currentPage * pageSize, (currentPage + 1) * pageSize)
  const observed = visible.map((skill, index) => ({
    skill,
    index,
    value: progress?.[skill.id]?.attempts ? progress[skill.id].mastery : null,
  }))
  const assessed = observed.filter((item) => item.value !== null)
  const shape = assessed.map((item) => {
    const location = point(item.index, visible.length, radius * item.value!)
    return `${location.x},${location.y}`
  }).join(' ')

  return <div className="radar-map">
    <div className="radar-toolbar">
      <div>
        <h3>Skill profile</h3>
        <p>{assessed.length} of {visible.length} skills assessed in this view</p>
      </div>
      {totalPages > 1 && <div className="radar-pages" aria-label="Skill groups">
        {Array.from({ length: totalPages }, (_, index) => <button
          key={index}
          type="button"
          aria-pressed={currentPage === index}
          className={currentPage === index ? 'selected' : ''}
          onClick={() => setPage(index)}
        >{index * pageSize + 1}–{Math.min((index + 1) * pageSize, skills.length)}</button>)}
      </div>}
    </div>
    <div className="radar-scroll">
      <svg className="radar-chart" viewBox="0 0 800 650" role="img" aria-label={`Radar chart of assessed skill estimates for skills ${currentPage * pageSize + 1} to ${currentPage * pageSize + visible.length}`}>
        {[.2, .4, .6, .8, 1].map((fraction) => <circle key={fraction} cx={center.x} cy={center.y} r={radius * fraction} className="radar-ring"/>)}
        {visible.map((skill, index) => {
          const end = point(index, visible.length, radius)
          return <line key={skill.id} x1={center.x} y1={center.y} x2={end.x} y2={end.y} className="radar-axis"/>
        })}
        {assessed.length >= 3 && <polygon points={shape} className="radar-area"/>}
        {assessed.map(({ skill, index, value }) => {
          const location = point(index, visible.length, radius * value!)
          return <circle key={skill.id} cx={location.x} cy={location.y} r="6" className="radar-point"><title>{skill.name}: {Math.round(value! * 100)}% estimated mastery</title></circle>
        })}
        {visible.map((skill, index) => {
          const location = point(index, visible.length, radius + 48)
          const words = lines(skill.name)
          const anchor = location.x < center.x - 25 ? 'end' : location.x > center.x + 25 ? 'start' : 'middle'
          const value = observed[index].value
          return <text key={skill.id} x={location.x} y={location.y - words.length * 9} textAnchor={anchor} className="radar-label">
            {words.map((line, lineIndex) => <tspan key={line} x={location.x} dy={lineIndex === 0 ? 0 : 19}>{line}</tspan>)}
            <tspan x={location.x} dy="18" className={value === null ? 'radar-label-muted' : 'radar-label-value'}>{value === null ? 'Not assessed' : `${Math.round(value * 100)}% estimate`}</tspan>
          </text>
        })}
      </svg>
    </div>
    <div className="radar-mobile-legend">{observed.map(({ skill, value }) => <div key={skill.id}><span>{skill.name}</span><strong>{value === null ? 'Not assessed' : `${Math.round(value * 100)}%`}</strong></div>)}</div>
    <p className="radar-note">Each ring represents 20% estimated mastery. Green points show assessed skills; unassessed skills have no score. The shaded area appears after three skills have been assessed.</p>
  </div>
}
