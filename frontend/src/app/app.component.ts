import { HttpClientModule } from '@angular/common/http';
import { Component, OnDestroy } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { DocumentAnswer, UserService } from './user-service.service';
import { PdfUploadComponent, UploadedPdf } from './shared/components/pdf-upload/pdf-upload.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [FormsModule, HttpClientModule, PdfUploadComponent],
  templateUrl: './app.component.html',
  styleUrls: ['./app.component.css'],
  providers: [UserService]
})
export class AppComponent implements OnDestroy {
  question = '';
  submitted = '';
  documentId = '';
  source = '';
  pending = false;
  error = '';
  answer?: DocumentAnswer;
  private request?: Subscription;

  constructor(private api: UserService) {}

  selectDocument(upload: UploadedPdf | null) {
    this.request?.unsubscribe();
    if (this.source) URL.revokeObjectURL(this.source);
    this.source = upload ? URL.createObjectURL(upload.file) : '';
    this.documentId = upload?.id ?? '';
    this.answer = undefined;
    this.pending = false;
    this.question = '';
    this.error = '';
  }

  ask() {
    if (!this.documentId || !this.question.trim() || this.pending) return;
    this.pending = true;
    this.error = '';
    this.answer = undefined;
    this.submitted = this.question.trim();
    this.request = this.api.chatWithPDF(this.documentId, this.submitted).subscribe({
      next: answer => {
        this.pending = false;
        this.answer = answer;
      },
      error: err => {
        this.pending = false;
        this.error = err.status === 404
          ? 'This document has expired. Upload it again.'
          : 'Could not reach the answer service. Please try again.';
      }
    });
  }

  ngOnDestroy() {
    this.selectDocument(null);
  }
}
