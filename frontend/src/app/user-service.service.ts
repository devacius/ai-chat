import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../environments/environment';
export interface DocumentAnswer {
  response: string;
  citations: {page: number; chunk_id: number; quote: string}[];
  insufficient_evidence: boolean;
}

export function documentHeaders() {
  const key = 'pdf-session';
  let token = sessionStorage.getItem(key);
  if (!token) {
    const bytes = crypto.getRandomValues(new Uint8Array(32));
    token = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
    sessionStorage.setItem(key, token);
  }
  return { 'X-Document-Session': token };
}

@Injectable({
  providedIn: 'root'
})
export class UserService {
  chatResponse='';
  private readonly BACKEND_URL= environment.apiBaseUrl;
  private readonly apiUrl = `${this.BACKEND_URL}/extract-query`; // Replace with your actual API URL
  private readonly chatApiUrl = `${this.BACKEND_URL}/chat`;

  constructor(private readonly http: HttpClient) { }


  /**
   * Call /chat endpoint to get response from PDF-based chatbot
   * @param fileId - Opaque ID returned by the PDF upload
   * @param message - User's question
   */
  chatWithPDF(fileId: string, message: string): Observable<DocumentAnswer> {
    const body = {
      file_id: fileId,
      message: message
    };

    return this.http.post<DocumentAnswer>(this.chatApiUrl, body, {headers: documentHeaders()});
  }
  // Method for making POST request with query parameters
  postWithQueryParams(queryParams: any, bodyData: any): Observable<any> {
    // Create HttpParams object
    let params = new HttpParams();
    
    // Add all query parameters
    Object.keys(queryParams).forEach(key => {
      params = params.append(key, queryParams[key]);
    });

    // Return the POST request observable
    return this.http.post(this.apiUrl, bodyData, { params });
  }

}
                      