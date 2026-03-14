# Contributing to SonicCert Coach

Thank you for your interest in contributing!

## Quick Start

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make your changes
4. Test thoroughly
5. Commit: `git commit -m 'Add amazing feature'`
6. Push: `git push origin feature/amazing-feature`
7. Open a Pull Request

## Development Setup

```bash
git clone https://github.com/yourusername/soniccert-coach.git
cd soniccert-coach
pip install -r requirements.txt
python main.py
```

## Code Style

- Follow PEP 8
- Keep functions small and focused
- Add docstrings to classes and functions
- Use type hints where helpful

## Testing

Before submitting:
- Test text mode: `python main.py`
- Test voice mode: `python voice_mode.py` (if you have a microphone)
- Verify memory persistence works
- Check that quiz generation is working

## Areas for Contribution

### High Priority
- Additional certification syllabi (Azure, GCP, Oracle)
- Improved speech detection algorithm
- Multi-turn quiz sessions with scoring
- Study plan generation

### Medium Priority
- Enhanced progress analytics
- Spaced repetition scheduling
- Export/import progress data
- Custom syllabus format

### Nice to Have
- Mobile app version
- Web interface
- Study group mode
- Integration with calendar apps

## Bug Reports

Please include:
- Python version
- Operating system
- Steps to reproduce
- Expected vs actual behavior
- Error messages (if any)

## Feature Requests

Open an issue with:
- Clear description of the feature
- Use case / problem it solves
- Proposed implementation (optional)

## Questions?

Open an issue or reach out via GitHub Discussions.

Thank you for helping make certification prep better! 🎓
