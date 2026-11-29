import { useEffect, useState } from 'react';
import {taskLink} from './useTaskLink';

function savedPage() {
  try {
    return taskLink()?'Projects':'Robots';
  } catch {return 'Robots';}
}

export function useOperatorPage() {
  const [page, setPage] = useState(savedPage);
  useEffect(() => {try {localStorage.setItem('homebrain-navigation-version','3');} catch {}}, []);
  return [page, setPage] as const;
}
