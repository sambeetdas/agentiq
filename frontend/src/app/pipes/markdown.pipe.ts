import { Pipe, PipeTransform, SecurityContext } from '@angular/core';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { marked } from 'marked';

/**
 * Renders a markdown string to sanitized HTML for use with [innerHTML].
 *
 * LLM responses are returned as markdown (bold, tables, lists, line breaks).
 * This pipe converts that markdown to HTML and runs it through Angular's
 * DOM sanitizer so untrusted model output cannot inject scripts/handlers.
 *
 * Usage:  <div [innerHTML]="text | markdown"></div>
 */
@Pipe({
  name: 'markdown',
  standalone: true
})
export class MarkdownPipe implements PipeTransform {
  constructor(private sanitizer: DomSanitizer) {}

  transform(value: string | null | undefined): SafeHtml {
    if (!value) return '';

    // GitHub-flavored markdown: tables, line breaks (\n -> <br>) etc.
    const html = marked.parse(value, {
      async: false,
      gfm: true,
      breaks: true
    }) as string;

    // Strip anything dangerous; keeps tables, lists, formatting, links.
    const safe = this.sanitizer.sanitize(SecurityContext.HTML, html) ?? '';
    return safe;
  }
}
