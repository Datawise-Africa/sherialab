import { useEffect, useState } from 'react';

export interface Bubble {
  width: number;
  height: number;
  left: number;
  top: number;
  duration: number;
  delay: number;
}

export function useBubbles(count: number): Bubble[] {
  const [bubbles, setBubbles] = useState<Bubble[]>([]);

  useEffect(() => {
    setBubbles(
      Array.from({ length: count }, () => ({
        width: Math.random() * 300 + 50,
        height: Math.random() * 300 + 50,
        left: Math.random() * 100,
        top: Math.random() * 100,
        duration: Math.random() * 10 + 10,
        delay: Math.random() * 5,
      }))
    );
  }, [count]);

  return bubbles;
}
