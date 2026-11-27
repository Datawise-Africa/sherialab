import { describe, expect, it } from 'vitest';
import { loadGTagScripts } from './add-google-tag';

describe('loadGTagScripts', () => {
  it('encodes the tag ID as a JavaScript string', () => {
    const result = loadGTagScripts("G-ABC');alert(1);//");

    expect(result.__html).toContain(`gtag('config', "G-ABC');alert(1);//");`);
    expect(result.__html).not.toContain(`gtag('config', 'G-ABC')`);
  });

  it('escapes a closing script sequence', () => {
    const result = loadGTagScripts('G-ABC</script><script>alert(1)</script>');

    expect(result.__html).not.toContain('</script>');
    expect(result.__html).toContain('\\u003c/script>');
  });
});
