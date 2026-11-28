import { useEffect, useState } from 'react';

function savedPage() {
  try {
    const page = localStorage.getItem('homebrain-page') || '';
    return ['Robots','Projects','Recordings','Jobs','Settings'].includes(page) ? page : 'Robots';
  } catch {return 'Robots';}
}

export function useOperatorPage() {
  const [page, setPage] = useState(savedPage);
  useEffect(() => {try {localStorage.setItem('homebrain-page', page);} catch {}}, [page]);
  return [page, setPage] as const;
}
