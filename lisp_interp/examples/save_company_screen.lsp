; save_company_screen.lsp
; =======================
; Keeps the first company-screen of each month, so that in time you can see how the companies chosen from it did ("Choosing companies, and
; checking the choice" in lisp_library_reference.md). A job on the Mac runs it each morning; tools/monthly_company_screen.plist is the job,
; and that section says how to install it. If this month's screen is saved already it says so and stops, in two seconds or so.
;
;   python3 lisp_interpreter.py examples/save_company_screen.lsp                  in morris_lisp/data/company_screens.db
;   python3 lisp_interpreter.py examples/save_company_screen.lsp path/to/the.db   in another file
;
; creds is the credentials file that init.lsp names. It needs the Schwab sign-in, and tries again the next day if that has run out.

(define arguments (command-line-arguments))
(define path (if (null? arguments) "/Users/morris/morris_lisp/data/company_screens.db" (car arguments)))

(save-monthly-company-screen creds path)
