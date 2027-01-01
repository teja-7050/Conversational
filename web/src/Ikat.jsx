// A band of Pochampally ikat. The stepped diamonds are the weave's own shape, and they
// stretch with the speaker's voice while the microphone is on.
const STEPS = [[0, 9], [1, 7], [2, 5], [3, 3], [4, 1]];
const COUNT = 9;

export default function Ikat({ level = 0, active = false }) {
  return (
    <svg className="ikat" viewBox="0 0 360 120" preserveAspectRatio="xMidYMid slice" shapeRendering="crispEdges" aria-hidden="true">
      {Array.from({ length: COUNT }, (_, i) => {
        const centre = Math.abs(i - (COUNT - 1) / 2);
        const stretch = active ? 0.45 + level * Math.max(0.25, 1.5 - centre * 0.28) : 1;
        return (
          <g key={i} transform={`translate(${i * 45} 60)`}>
            <g className="diamond" style={{ transform: `scaleY(${stretch})` }}>
              {STEPS.map(([x, half]) => (
                <g key={x}>
                  {(x ? [-x, x] : [0]).map((side) => (
                    <rect key={side} x={side * 4.5 - 2.25} y={-half * 5} width="4.6" height={half * 10} fill="var(--turmeric)" />
                  ))}
                </g>
              ))}
              {[-1, 0, 1].map((x) => (
                <rect key={x} x={x * 4.5 - 2.25} y={x ? -10 : -20} width="4.6" height={x ? 20 : 40} fill="var(--magenta)" />
              ))}
              <rect x="-2.25" y="-7" width="4.6" height="14" fill="#fff" />
            </g>
          </g>
        );
      })}
    </svg>
  );
}
