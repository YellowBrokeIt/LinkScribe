"""Check actual guarded native trace, not general translation quality."""
import argparse
import json
from pathlib import Path


GROUPS = {
    2: (
        ("Nikos brought the microphones on Tuesday and checked their cables before anyone began recording.",
         "He copied the original files to the local archive, but he did not erase them from the recorder."),
        ("The speaker had read it from a training example.",
         "The archive team wanted the whole quotation retained, together with the explanation that it was an example."),
    ),
    3: (
        ("The last review session would begin at 16:30, and Maria would bring the yellow box.",
         "The meeting ended without approval to publish any additional interviews."),
    ),
}


def verify(report, window):
    trial = report['focused_trial']
    if (report['complete'] is not True or report['automatic_status'] != 'pass'
            or trial['context_window'] != window or trial['runtime_matches'] is not True
            or trial['source_unchanged'] is not True or trial['process_memory_budget_passed'] is not True):
        raise ValueError('Native execution, identity or resource check did not pass')
    cases = {case['id']: case for case in report['cases']}
    if set(cases) != {'holdout-en-el-objects-and-times', 'long-en-el-community-archive'}:
        raise ValueError('Unexpected trial case selection')
    case = cases['long-en-el-community-archive']
    output = case['translation'][0]['text']
    requests = [r for r in case['requests'] if r['kind'] == 'inference']
    recovered = []
    for group in GROUPS[window]:
        grouped = ' '.join(group)
        starts = [i for i, r in enumerate(requests) if grouped in r['request']['source_texts']]
        if len(starts) != 1:
            raise ValueError(f'Expected exactly one grouped request: {grouped}')
        replies = []
        for sentence in group:
            matches = [(r, j) for r in requests[starts[0]+1:]
                       for j, text in enumerate(r['request']['source_texts']) if text == sentence]
            if len(matches) != 1:
                raise ValueError(f'Expected exactly one subsequent fallback: {sentence}')
            record, index = matches[0]
            tokens = record['response_tokens'][index][0]
            if (record['raw_evidence_available'] is not True or not tokens
                    or tokens[-1] != '</s>' or '<unk>' in tokens):
                raise ValueError(f'Fallback has incomplete raw evidence: {sentence}')
            # The pinned SentencePiece model uses the ordinary whitespace marker.
            # This check is intentionally scoped to the exposed sentences, not
            # a general-purpose detokenizer or a semantic-equivalence checker.
            decoded = ''.join(tokens[:-1]).replace('▁', ' ').strip()
            if not decoded or decoded not in output:
                raise ValueError(f'Fallback reply was not projected: {sentence}')
            replies.append(decoded)
        if ' '.join(replies) not in output:
            raise ValueError(f'Fallback replies were not projected together in order: {grouped}')
        recovered.extend(group)
    return {'window': window, 'recovered_source_sentences': recovered,
            'native_trace_verified': True, 'semantic_quality': 'unreviewed'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('window', type=int, choices=GROUPS)
    args = parser.parse_args()
    print(json.dumps(verify(json.loads(args.report.read_text(encoding='utf-8')), args.window),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
