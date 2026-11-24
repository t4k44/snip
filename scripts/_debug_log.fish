function _debug_log
  set -q DEBUG; or return
  test "$DEBUG" = 1; or return

  set -l caller (status stack-trace | string match -r "in function '.*?'" | string replace -r "in function '(.*?)'" '$1')

  if test (count $caller) -lt 2
    set caller "main"
  else
    set caller $caller[2]
  end

  printf "%s [DEBUG] %s : %s\n" (date +%T) "$caller" "$argv" >&2
end
