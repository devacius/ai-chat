import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { AppComponent } from './app.component';
import { UserService } from './user-service.service';

describe('PDF answers', () => {
  it('uses the upload ID and clears the previous page link on replacement', () => {
    const fixture = TestBed.createComponent(AppComponent);
    const app = fixture.componentInstance;
    const service = fixture.debugElement.injector.get(UserService);
    const chat = spyOn(service, 'chatWithPDF').and.returnValue(of({
      response: 'Six days',
      insufficient_evidence: false,
      citations: [{page: 3, chunk_id: 1, quote: 'Six days'}]
    }));
    const file = new File(['sample'], 'sample.pdf', {type: 'application/pdf'});
    app.selectDocument({id: 'first', file});
    app.question = 'How long?';
    app.ask();
    fixture.detectChanges();
    expect(chat).toHaveBeenCalledWith('first', 'How long?');
    expect(fixture.nativeElement.querySelector('blockquote a').hash).toBe('#page=3');
    app.selectDocument({id: 'second', file});
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('blockquote')).toBeNull();
  });

  it('renders insufficient evidence without a link', () => {
    const fixture = TestBed.createComponent(AppComponent);
    fixture.componentInstance.answer = {
      response: 'Please clarify.', insufficient_evidence: true, citations: []
    };
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('aside').textContent).toContain('Not enough evidence');
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
  });
});
