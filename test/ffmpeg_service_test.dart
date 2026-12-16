import 'package:flutter_test/flutter_test.dart';
import 'package:media_scaler/services/app_settings.dart';
import 'package:media_scaler/services/conversion_progress.dart';
import 'package:media_scaler/services/ffmpeg_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  test('progress waits for samples and resets the estimate on retry', () {
    final progress = ConversionProgress();
    progress.update(.2);
    expect(progress.remaining(const Duration(seconds: 2)), isNull);
    progress.update(.15);
    expect(progress.value, .2);
    progress.update(.4);
    expect(
      progress.remaining(const Duration(seconds: 4)),
      const Duration(seconds: 6),
    );
    progress.resetEstimate(const Duration(seconds: 4));
    expect(progress.value, .4);
    expect(progress.remaining(const Duration(seconds: 5)), isNull);
    progress.retry(const Duration(seconds: 4));
    expect(progress.value, 0);
    expect(progress.remaining(const Duration(seconds: 5)), isNull);
    progress.update(1);
    expect(progress.remaining(const Duration(seconds: 6)), Duration.zero);
  });

  test(
    'Quick Sync HEVC uses its default preset and honors video quality',
    () async {
      SharedPreferences.setMockInitialValues({});
      final settings = await AppSettings.load();
      settings.videoQuality = VideoQuality.high;
      final service = FfmpegService();

      for (final normalQuality in NormalQuality.values) {
        settings.normalQuality = normalQuality;
        expect(service.videoQualityArgs(settings.conversion, 'hevc_qsv'), [
          '-global_quality',
          '19',
        ]);
      }
      settings.normalQuality = NormalQuality.standard;
      expect(service.videoQualityArgs(settings.conversion, 'h264_qsv'), [
        '-preset',
        'faster',
        '-global_quality',
        '19',
      ]);
    },
  );
}
