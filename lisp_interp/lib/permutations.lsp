; permutations.lsp
;
; (permutations items) is a generator (see "Generators" in
; lisp_interpreter_reference.md) of every order that the elements of a list
; can be put in. Each is a new list, and is made only when it is asked for.
;
; Usage:
;   (generator->list (permutations '(a b c)))
;   ; => ((a b c) (a c b) (b a c) (b c a) (c a b) (c b a))
;   (dolist (order (permutations '(1 2 3))) (print order))
;
; How it works: each element that is left takes its turn as the next one,
; followed by every order of the others. For (a b c), that is a and then
; every order of (b c), then b and every order of (a c), then c and every
; order of (a b).
;
; A list of n elements has n! permutations: 10 elements have 3,628,800. So go
; through them one at a time, and stop when you have what you want, rather
; than make a list of them all.

(define-generator (permutations items)
  "Every permutation of the list items, each as a new list: a generator. The first is items as it is, and they go on in the
order of the elements' places in it. Elements that are equal count as different ones, so '(a a) has two permutations."
  (unless (list? items)
    (error "permutations: expected a list, not" items))
  ; chosen has the elements chosen so far, the last one first; left has the others, in their order in items
  (define (choose-the-rest chosen left)
    (if (null? left)
        (yield (reverse chosen))
        (do ((passed '() (cons (car ahead) passed))      ; the elements of left that have had their turn, the last one first,
             (ahead left (cdr ahead)))                   ; and those that haven't: the first of them has its turn now
            ((null? ahead))
          (choose-the-rest (cons (car ahead) chosen)
                           (append (reverse passed) (cdr ahead))))))
  (choose-the-rest '() items))
