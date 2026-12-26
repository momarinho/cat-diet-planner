import { useTranslation } from 'react-i18next';

import type { WeightRecord } from '../../types/api';

export function formatWeight(value: number, lang: string): string {
  return value.toLocaleString(lang === 'en' ? 'en-US' : 'pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function WeightChart({
  records,
  idealWeight,
  lang,
}: {
  records: WeightRecord[];
  idealWeight: number | null;
  lang: string;
}) {
  const { t } = useTranslation();
  const chronological = [...records].reverse();

  if (chronological.length < 2) {
    return (
      <p className="text-[13px] text-on-surface-variant py-4 text-center">
        {t('cats.trendEmpty')}
      </p>
    );
  }

  const values = chronological.map((r) => r.weight_kg);
  if (idealWeight !== null) values.push(idealWeight);
  const minVal = Math.min(...values) - 0.3;
  const maxVal = Math.max(...values) + 0.3;
  const span = Math.max(maxVal - minVal, 0.5);

  const width = 320;
  const height = 128;
  const padX = 28;
  const padTop = 18;
  const padBottom = 26;
  const plotW = width - padX * 2;
  const plotH = height - padTop - padBottom;

  const toX = (idx: number) =>
    chronological.length === 1 ? width / 2 : padX + (idx / (chronological.length - 1)) * plotW;
  const toY = (val: number) => padTop + ((maxVal - val) / span) * plotH;

  const linePath = chronological
    .map((r, i) => `${i === 0 ? 'M' : 'L'} ${toX(i).toFixed(1)} ${toY(r.weight_kg).toFixed(1)}`)
    .join(' ');
  const targetY = idealWeight !== null ? toY(idealWeight) : null;

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-32">
      {targetY !== null && (
        <>
          <line
            x1={padX}
            y1={targetY}
            x2={width - padX}
            y2={targetY}
            stroke="#2F7D63"
            strokeWidth="1.5"
            strokeDasharray="5 4"
          />
          <rect
            x={width - 108}
            y={Math.max(2, targetY - 18)}
            width="84"
            height="17"
            rx="8.5"
            fill="#E3F4EC"
          />
          <text
            x={width - 66}
            y={Math.max(13, targetY - 6)}
            textAnchor="middle"
            fill="#176B52"
            fontSize="10"
            fontWeight="700"
          >
            {t('cats.trendTarget', {
              value: idealWeight?.toFixed(1).replace('.', lang === 'en' ? '.' : ','),
            })}
          </text>
        </>
      )}
      <path
        d={linePath}
        fill="none"
        stroke="#E07A5F"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {chronological.map((r, i) => (
        <circle
          key={r.id}
          cx={toX(i)}
          cy={toY(r.weight_kg)}
          r={i === chronological.length - 1 ? 5 : 3.5}
          fill={i === chronological.length - 1 ? '#E07A5F' : '#FFFFFF'}
          stroke={i === chronological.length - 1 ? '#FFFFFF' : '#E07A5F'}
          strokeWidth="2"
        />
      ))}
    </svg>
  );
}
