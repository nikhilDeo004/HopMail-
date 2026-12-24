import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  Rectangle,
  ResponsiveContainer,
  Sector,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { SENTIMENT_HEX } from "@/lib/utils";


const GRID = "#52525b55";
const AXIS = { stroke: "#9ca3af", fontSize: 11 };
const TIP = {
  cursor: false,
  contentStyle: {
    background: "#111",
    border: "1px solid #333",
    borderRadius: 8,
    fontSize: 12,
  },
};

const gentleActiveBar = (shape) => {
  const color = shape.fill || "#8ab4ff";
  return (
    <Rectangle
      {...shape}
      x={shape.x - 1}
      y={shape.y - 1}
      width={shape.width + 2}
      height={shape.height + 2}
      style={{ filter: `drop-shadow(0 0 4px ${color}55)` }}
    />
  );
};

const gentleActiveSector = (shape) => {
  const color = shape.fill || "#8ab4ff";
  return (
    <Sector
      {...shape}
      outerRadius={shape.outerRadius + 3}
      style={{ filter: `drop-shadow(0 0 4px ${color}55)` }}
    />
  );
};
const PALETTE = [
  "#8ab4ff",
  "#f59e0b",
  "#a78bfa",
  "#34d399",
  "#f472b6",
  "#22d3ee",
];


export function SentimentDonut({ data }) {
  const rows = Object.entries(data || {}).map(([name, value]) => ({
    name,
    value,
  }));

  if (!rows.some((row) => row.value)) {
    return (
      <p className="py-10 text-center text-sm text-muted">
        No analysed mails yet
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={220}>
      <PieChart>
        <Pie
          data={rows}
          dataKey="value"
          nameKey="name"
          innerRadius={55}
          outerRadius={85}
          paddingAngle={2}
          stroke="none"
          activeShape={gentleActiveSector}
        >
          {rows.map((row) => (
            <Cell key={row.name} fill={SENTIMENT_HEX[row.name]} />
          ))}
        </Pie>
        <Tooltip {...TIP} />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  );
}


export function ImportanceBars({ data }) {
  if (!data?.length) {
    return (
      <p className="py-10 text-center text-sm text-muted">
        No analysed mails yet
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} layout="vertical" margin={{ left: 20 }}>
        <CartesianGrid stroke={GRID} horizontal={false} />
        <XAxis type="number" allowDecimals={false} {...AXIS} />
        <YAxis
          type="category"
          dataKey="name"
          width={110}
          {...AXIS}
        />
        <Tooltip {...TIP} />
        <Bar dataKey="count" radius={4} activeBar={gentleActiveBar}>
          {data.map((row) => (
            <Cell key={row.name} fill={row.color} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}


export function SentimentTrend({ data }) {
  if (!data?.length) {
    return (
      <p className="py-10 text-center text-sm text-muted">
        No data in this range
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={data}>
        <CartesianGrid stroke={GRID} />
        <XAxis dataKey="date" {...AXIS} />
        <YAxis allowDecimals={false} {...AXIS} />
        <Tooltip {...TIP} />
        <Legend />
        {["Positive", "Negative", "Neutral"].map((sentiment) => (
          <Line
            key={sentiment}
            dataKey={sentiment}
            stroke={SENTIMENT_HEX[sentiment]}
            dot={false}
            strokeWidth={2}
            activeDot={{
              r: 4,
              strokeWidth: 0,
              style: { filter: `drop-shadow(0 0 4px ${SENTIMENT_HEX[sentiment]}88)` },
            }}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}


export function VolumeTrend({ data }) {
  if (!data?.length || !data.some((row) => row.count > 0)) {
    return (
      <p className="py-10 text-center text-sm text-muted">
        No data in this range
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={data}>
        <CartesianGrid stroke={GRID} />
        <XAxis dataKey="date" {...AXIS} />
        <YAxis allowDecimals={false} {...AXIS} />
        <Tooltip {...TIP} />
        <Line
          type="monotone"
          dataKey="count"
          name="Mails"
          stroke="#a78bfa"
          strokeWidth={2}
          dot={{ r: 3 }}
          activeDot={{ r: 5 }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}


export function SentimentByDepartment({ data }) {
  if (!data?.length) {
    return (
      <p className="py-10 text-center text-sm text-muted">
        No analysed mails yet
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 12, left: 0 }}>
        <CartesianGrid stroke={GRID} />
        <XAxis
          dataKey="department"
          interval={0}
          angle={-20}
          textAnchor="end"
          height={56}
          {...AXIS}
        />
        <YAxis allowDecimals={false} {...AXIS} />
        <Tooltip {...TIP} />
        <Legend />
        {["Positive", "Negative", "Neutral"].map((sentiment) => (
          <Bar
            key={sentiment}
            dataKey={sentiment}
            stackId="sentiment"
            fill={SENTIMENT_HEX[sentiment]}
            activeBar={gentleActiveBar}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}


export function SimpleBars({
  data,
  x,
  y = "count",
  height = 220,
  color = "#8ab4ff",
}) {
  if (!data?.length) {
    return (
      <p className="py-10 text-center text-sm text-muted">
        No data in this range
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data}>
        <CartesianGrid stroke={GRID} />
        <XAxis dataKey={x} {...AXIS} />
        <YAxis allowDecimals={false} {...AXIS} />
        <Tooltip {...TIP} />
        <Bar dataKey={y} fill={color} radius={4} activeBar={gentleActiveBar} />
      </BarChart>
    </ResponsiveContainer>
  );
}


export function StackedByDept({ data }) {
  if (!data?.length) {
    return (
      <p className="py-10 text-center text-sm text-muted">
        No data in this range
      </p>
    );
  }

  const keys = Object.keys(data[0]).filter(
    (key) => key !== "department",
  );

  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data}>
        <CartesianGrid stroke={GRID} />
        <XAxis dataKey="department" {...AXIS} />
        <YAxis allowDecimals={false} {...AXIS} />
        <Tooltip {...TIP} />
        <Legend />
        {keys.map((key, index) => (
          <Bar
            key={key}
            dataKey={key}
            stackId="a"
            fill={PALETTE[index % PALETTE.length]}
            activeBar={gentleActiveBar}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
