import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import type { Room } from './Analytics'
export default function Graphs({
  room,
  history,
  completed,
  possible,
}: {
  room: Room
  history: { number: number; percent: number }[]
  completed: number
  possible: number
}) {
  return (
    <div className="graphs">
      <section>
        <h3>Quiz averages (%)</h3>
        <ResponsiveContainer width="100%" height={210}>
          <BarChart data={room.quizzes}>
            <XAxis dataKey="title" tick={{ fontSize: 11 }} />
            <YAxis width={35} domain={[0, 100]} />
            <Tooltip />
            <Bar dataKey="average" fill="#23644e" radius={[5, 5, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </section>
      <section>
        <h3>Submissions by time (%)</h3>
        <ResponsiveContainer width="100%" height={210}>
          <LineChart data={history}>
            <XAxis dataKey="number" />
            <YAxis width={35} domain={[0, 100]} />
            <Tooltip />
            <Line type="linear" dataKey="percent" stroke="#246c83" strokeWidth={3} />
          </LineChart>
        </ResponsiveContainer>
      </section>
      <section>
        <h3>Quiz completion</h3>
        <ResponsiveContainer width="100%" height={175}>
          <PieChart>
            <Pie
              data={[
                { name: 'Submitted', count: completed },
                { name: 'Outstanding', count: possible - completed },
              ]}
              dataKey="count"
              innerRadius={45}
              outerRadius={70}
            >
              <Cell fill="#206349" />
              <Cell fill="#dce6de" />
            </Pie>
            <Tooltip />
          </PieChart>
        </ResponsiveContainer>
        <small>
          {completed} of {possible} submitted
        </small>
      </section>
    </div>
  )
}
