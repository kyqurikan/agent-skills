require 'base64'
require 'date'
require 'json'
require 'psych'

TAG = '[\p{L}\p{M}\p{N}_.\/-]+'
HEADER = /\A##{TAG}(?:[ \t]+##{TAG})*[ \t]*\z/
SCALAR = /\A#{TAG}\z/
SCANNER = Psych::ScalarScanner.new(Psych::ClassLoader.new)

class Anomaly < StandardError; end

def body(line)
  (line || '').sub(/\r?\n\z/, '')
end

def bare_string?(value)
  SCALAR.match?(value) && SCANNER.tokenize(value).is_a?(String)
end

def frame(lines)
  return [nil, nil] unless body(lines[0]) == '---'
  closing = (1...lines.length).find { |i| body(lines[i]) == '---' }
  raise Anomaly, 'Unclosed YAML frontmatter' unless closing
  docs = Psych.parse_stream(lines[1...closing].join).children
  root = docs.first&.root
  if docs.length > 1 || (root && !root.is_a?(Psych::Nodes::Mapping))
    raise Anomaly, 'Frontmatter is not one YAML mapping'
  end
  if root && root.style == Psych::Nodes::Mapping::FLOW
    raise Anomaly, 'Flow-style frontmatter requires review'
  end
  pairs = root ? root.children.each_slice(2).to_a : []
  keys = pairs.map(&:first)
  unless keys.all? { |key| key.is_a?(Psych::Nodes::Scalar) } && keys.map(&:value).uniq.length == keys.length
    raise Anomaly, 'Complex or duplicate YAML keys'
  end
  raise Anomaly, 'YAML merge key can conceal tag metadata' if keys.any? { |key| key.value == '<<' }
  [closing, pairs.find { |key, _| key.value == 'tags' }]
rescue Psych::SyntaxError => error
  raise Anomaly, "Invalid frontmatter YAML at line #{error.line}"
end

def stray_header(lines, start, adjacent)
  fence = nil
  (start...lines.length).each do |i|
    line = body(lines[i])
    marker = line.match(/\A {0,3}(`{3,}|~{3,})(.*)\z/)
    if fence
      fence = nil if marker && marker[1][0] == fence[0] && marker[1].length >= fence.length && marker[2].strip.empty?
    elsif marker
      fence = marker[1]
    elsif i != adjacent && HEADER.match?(line)
      return i + 1
    end
  end
  nil
end

def tag_span(key, list, lines, closing)
  first = key.start_line + 1
  unless /\A(?:tags|"tags"|'tags')[ \t]*:/.match?(body(lines[first]))
    raise Anomaly, 'Tags property must start on its own top-level line'
  end
  last = if list.style == Psych::Nodes::Sequence::FLOW
           list.end_line + 1
         else
           list.children.last.end_line + 1
         end
  raise Anomaly, 'Unsupported tags property layout' unless (first...closing).cover?(last)
  range = first..last
  # Tags with comments are not silently rewritten. Ignore # in a quoted scalar.
  if lines[range].any? { |line| body(line).gsub(/"(?:\\.|[^"\\])*"|'(?:''|[^'])*'/, '').match?(/(?:^|[ \t])#/) } || lines[range].any? { |line| line.strip.empty? }
    raise Anomaly, 'Comment or blank line inside tags property'
  end
  range
end

def properties(original)
  raise Anomaly, 'Invalid UTF-8 or UTF-8 BOM' unless original.valid_encoding? && !original.start_with?("\uFEFF")
  endings = original.scan(/\r\n|\r|\n/).uniq
  raise Anomaly, 'Mixed or unsupported line endings' if endings.length > 1 || endings == ["\r"]
  eol = endings.first || "\n"
  lines = original.lines
  closing, pair = frame(lines)
  start = closing ? closing + 1 : 0
  header = HEADER.match?(body(lines[start])) ? body(lines[start]).split.map { |tag| tag.delete_prefix('#') } : []
  stray = stray_header(lines, start, header.empty? ? nil : start)
  raise Anomaly, "Nonadjacent tag-only line at #{stray}" if stray
  values = []
  span = nil
  if pair
    key, list = pair
    unless key.tag.nil? && key.anchor.nil? && list.is_a?(Psych::Nodes::Sequence) && list.anchor.nil? && list.tag.nil? && !list.children.empty?
      raise Anomaly, 'Unsupported or empty tags list'
    end
    values = list.children.map do |node|
      unless node.is_a?(Psych::Nodes::Scalar) && node.tag.nil? && node.anchor.nil? && (!node.plain || SCANNER.tokenize(node.value).is_a?(String))
        raise Anomaly, 'Tags list contains a non-string or special YAML value'
      end
      node.value.delete_prefix('#')
    end
    span = tag_span(key, list, lines, closing)
  end
  intended = values + header
  return {status: 'untagged'} if intended.empty?
  raise Anomaly, 'A tag cannot be emitted as a bare YAML string' unless intended.all? { |tag| bare_string?(tag) }
  normalized = ["tags:#{eol}"] + intended.map { |tag| "  - #{tag}#{eol}" }
  payload = lines[(start + (header.empty? ? 0 : 1))..-1].join
  if closing
    parts = span ? lines[1...span.begin] + normalized + lines[(span.end + 1)...closing] : lines[1...closing] + normalized
    output = lines[0] + parts.join + lines[closing] + payload
  else
    close = payload.empty? && !original.end_with?("\n") ? '---' : "---#{eol}"
    output = "---#{eol}" + normalized.join + close + payload
  end
  raise Anomaly, 'Final-newline state would change' unless output.end_with?("\n") == original.end_with?("\n")
  return {status: 'compliant'} if output == original
  # Verify the exact stored values and that this document is now a no-op.
  raise Anomaly, 'Normalized frontmatter is not idempotent' unless properties(output)[:status] == 'compliant'
  {status: 'ready', bytes: Base64.strict_encode64(output)}
end

mode = ARGV.fetch(0)
inputs = JSON.parse(STDIN.read)
result = case mode
         when 'properties'
           inputs.transform_values do |encoded|
             properties(Base64.strict_decode64(encoded).force_encoding(Encoding::UTF_8))
           rescue Anomaly, ArgumentError, RangeError => error
             {status: 'properties_anomaly', detail: error.message}
           end
         when 'bare'
           inputs.to_h { |tag| [tag, bare_string?(tag)] }
         when 'wiki'
           inputs.transform_values do |encoded|
             raw = Base64.strict_decode64(encoded).force_encoding(Encoding::UTF_8)
             raise Anomaly, 'Invalid UTF-8' unless raw.valid_encoding?
             frame(raw.lines)
             true
           end
         else
           raise ArgumentError, 'Unknown frontmatter mode'
         end
puts JSON.generate(result)
