import { Component, signal, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { QueryService } from '../../services/query.service';
import { User } from '../../models';

@Component({
  selector: 'app-users',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './users.component.html',
  styleUrl: './users.component.scss',
})
export class UsersComponent implements OnInit {
  users = signal<User[]>([]);
  loading = signal(true);
  error = signal('');

  showModal = signal(false);
  formFullName = '';
  formEmail = '';
  formPassword = '';
  formRole = 'Consultant';
  formError = signal('');
  saving = signal(false);

  confirmingDelete = signal<number | null>(null);
  deleting = signal(false);

  constructor(private queryService: QueryService) {}

  ngOnInit() {
    this.loadUsers();
  }

  loadUsers() {
    this.loading.set(true);
    this.queryService.getUsers().subscribe({
      next: (users) => { this.users.set(users); this.loading.set(false); },
      error: () => { this.error.set('Failed to load users.'); this.loading.set(false); },
    });
  }

  openAddModal() {
    this.formFullName = '';
    this.formEmail = '';
    this.formPassword = '';
    this.formRole = 'Consultant';
    this.formError.set('');
    this.showModal.set(true);
  }

  closeModal() { this.showModal.set(false); }

  saveModal() {
    this.formError.set('');
    if (!this.formFullName.trim()) { this.formError.set('Full name is required.'); return; }
    if (!this.formEmail.trim()) { this.formError.set('Email is required.'); return; }
    if (!this.formPassword) { this.formError.set('Password is required.'); return; }

    this.saving.set(true);
    this.queryService.createUser({
      full_name: this.formFullName.trim(),
      email: this.formEmail.trim(),
      password: this.formPassword,
      role: this.formRole,
    }).subscribe({
      next: (user) => {
        this.users.set([...this.users(), user]);
        this.saving.set(false);
        this.closeModal();
      },
      error: (err) => {
        this.formError.set(err.error?.detail ?? 'Failed to create user.');
        this.saving.set(false);
      },
    });
  }

  requestDelete(id: number) { this.confirmingDelete.set(id); }
  cancelDelete() { this.confirmingDelete.set(null); }

  confirmDelete(id: number) {
    this.deleting.set(true);
    this.queryService.deleteUser(id).subscribe({
      next: () => {
        this.users.set(this.users().filter(u => u.id !== id));
        this.confirmingDelete.set(null);
        this.deleting.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail ?? 'Failed to delete user.');
        this.confirmingDelete.set(null);
        this.deleting.set(false);
      },
    });
  }

  roleClass(role: string) {
    return role === 'Administrator' ? 'badge-admin' : 'badge-consultant';
  }
}
