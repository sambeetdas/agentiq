import { Component, signal } from '@angular/core';
import { CommonModule } from '@angular/common';

interface HelpSection {
  id: string;
  icon: string;
  label: string;
}

@Component({
  selector: 'app-help',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './help.component.html',
  styleUrl: './help.component.scss'
})
export class HelpComponent {
  activeSection = signal('about');

  sections: HelpSection[] = [
    { id: 'about',       icon: 'info',            label: 'About AgentIQ'      },
    { id: 'roles',       icon: 'manage_accounts', label: 'User Roles & Access' },
    { id: 'navigation',  icon: 'map',             label: 'Navigation'          },
    { id: 'concepts',    icon: 'lightbulb',       label: 'Key Concepts'        },
    { id: 'workflows',   icon: 'account_tree',    label: 'Workflows'           },
    { id: 'features',    icon: 'auto_awesome',    label: 'AI Features'         },
    { id: 'mcp',         icon: 'extension',       label: 'MCP Servers'         },
    { id: 'api',         icon: 'api',             label: 'External API'        },
    { id: 'faq',         icon: 'quiz',            label: 'FAQ'                 },
  ];

  setSection(id: string) {
    this.activeSection.set(id);
  }
}
