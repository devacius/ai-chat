import { documentHeaders } from '../../../user-service.service';
import { Component, EventEmitter, Output } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../../environments/environment';

export interface UploadedPdf {
  file: File;
  id: string;
}

@Component({
  selector: 'app-pdf-upload',
  standalone: true,
  templateUrl: './pdf-upload.component.html',
  styleUrls: ['./pdf-upload.component.css']
})
export class PdfUploadComponent {
  @Output() changed = new EventEmitter<UploadedPdf | null>();
  status = '';
  uploading = false;

  constructor(private http: HttpClient) {}

  upload(input: HTMLInputElement) {
    const file = input.files?.[0];
    if (!file || this.uploading) return;
    input.value = '';
    this.changed.emit(null);
    if (file.type !== 'application/pdf' || file.size > 10 * 1024 * 1024) {
      this.status = 'Choose a PDF up to 10 MB.';
      return;
    }
    this.uploading = true;
    this.status = 'Reading ' + file.name + '…';
    const data = new FormData();
    data.append('file', file);
    this.http.post<{file_id: string}>(environment.apiBaseUrl + '/upload-pdf', data, {headers: documentHeaders()}).subscribe({
      next: result => {
        this.uploading = false;
        this.status = file.name;
        this.changed.emit({file, id: result.file_id});
      },
      error: err => {
        this.uploading = false;
        this.status = typeof err.error?.detail === 'string'
          ? err.error.detail : 'Upload failed. Try again.';
      }
    });
  }
}
