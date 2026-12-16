/// Estimates remaining time from advancing samples, smoothing short bursts.
class ConversionProgress {
  double value = 0;
  double _previous = 0;
  Duration _sampleTime = Duration.zero;
  double? _rate;
  int _samples = 0;

  void update(double progress) {
    if (progress.isFinite && progress > value) {
      value = progress.clamp(0, 1);
    }
  }

  Duration? remaining(Duration elapsed) {
    if (value == 1) return Duration.zero;
    final millis = (elapsed - _sampleTime).inMilliseconds;
    if (value > _previous && millis >= 500) {
      final rate = (value - _previous) / millis;
      _rate = _rate == null ? rate : .30 * rate + .70 * _rate!;
      _previous = value;
      _sampleTime = elapsed;
      _samples++;
    }
    if (_samples < 2 || value < .02 || value > .94) return null;
    return Duration(milliseconds: ((1 - value) / _rate!).round());
  }

  void retry(Duration elapsed) {
    value = 0;
    resetEstimate(elapsed);
  }

  void resetEstimate(Duration elapsed) {
    _previous = value;
    _rate = null;
    _samples = 0;
    _sampleTime = elapsed;
  }
}
