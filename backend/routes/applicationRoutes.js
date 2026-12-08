import express from 'express';
import fs from 'fs';
import path from 'path';
import FormData from 'form-data';
import fetch from 'node-fetch'; // May need to install node-fetch or use native fetch if Node >= 18
import Application from '../models/Application.js';
import Job from '../models/Job.js';
import User from '../models/User.js';
import InterviewSlot from '../models/InterviewSlot.js';
import { protect, adminOnly } from '../middleware/authMiddleware.js';
import { evaluateApplicationRules } from '../utils/rulesEngine.js';
import { getResumeFilePath } from '../utils/resumeHelper.js';

const router = express.Router();

/**
 * @route POST /api/applications/:jobId
 * @desc Apply for a job and calculate AI match score
 * @access Private (Student only)
 */
router.post('/:jobId', protect, async (req, res) => {
  try {
    if (req.user.role !== 'student') {
      return res.status(403).json({ message: 'Only students can apply' });
    }

    const { jobId } = req.params;
    const userId = req.user.id;

    // 1. Check if application already exists
    const existingApp = await Application.findOne({ user: userId, job: jobId });
    if (existingApp) {
      return res.status(400).json({ message: 'You have already applied for this job' });
    }

    // 2. Get Job and User details
    const job = await Job.findById(jobId);
    if (!job) return res.status(404).json({ message: 'Job not found' });

    if (job.status === 'closed') {
      return res.status(400).json({ message: 'Applications for this job drive are closed and no longer being accepted.' });
    }

    const user = await User.findById(userId);
    if (!user.resumeUrl) {
      return res.status(400).json({ message: 'Please upload a resume first' });
    }

    // Evaluate against campus policies
    const ruleEvaluation = evaluateApplicationRules(user, job);
    if (!ruleEvaluation.allowed) {
      return res.status(403).json({ message: ruleEvaluation.reason });
    }

    if (user.isBlacklisted) {
      return res.status(403).json({ message: 'You are blacklisted from applying to jobs.' });
    }

    // 3. Connect to AI Microservice for parsing and matching
    let matchScore = null;

    let aiFeedback = "AI matching failed.";

    try {
      const filePath = getResumeFilePath(user.resumeUrl);
      if (!filePath || !fs.existsSync(filePath)) {
        throw new Error('Resume file not found on server');
      }

      // Parse PDF using FastAPI
      const formData = new FormData();
      formData.append('file', fs.createReadStream(filePath));

      const parseRes = await fetch('http://localhost:8000/api/parse-pdf', {
        method: 'POST',
        body: formData,
      });
      
      if (!parseRes.ok) throw new Error('Failed to parse PDF');
      
      const parseData = await parseRes.json();
      const resumeText = parseData.parsed_text;

      // Get Match Score using FastAPI
      const requiredList = job.requirements || job.requiredSkills || [];
      const matchReq = await fetch('http://localhost:8000/api/match', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          resume_text: resumeText,
          job_description: `${job.description || ''} ${requiredList.join(' ')}`.trim()
        })
      });

      if (matchReq.ok) {
        const matchData = await matchReq.json();
        matchScore = matchData.match_score;
        aiFeedback = "Successfully matched using AI";
      }

    } catch (aiError) {
      console.error('AI Error:', aiError);
      // Fallback to manual review if AI fails
    }

    // 4. Save Application
    const newApplication = new Application({
      user: userId,
      job: jobId,
      matchScore: matchScore,
      aiFeedback: aiFeedback
    });

    await newApplication.save();
    res.status(201).json({ message: 'Application submitted successfully', matchScore });

  } catch (error) {
    res.status(500).json({ message: 'Server error', error: error.message });
  }
});

/**
 * @route GET /api/applications/job/:jobId
 * @desc Get all applications for a specific job
 * @access Private (Admin only)
 */
router.get('/job/:jobId', protect, adminOnly, async (req, res) => {
  try {
    const applications = await Application.find({ job: req.params.jobId })
      .populate({
        path: 'user',
        select: 'name email usn cgpa branch batch tenthMarks twelfthMarks activeBacklogs historyOfBacklogs skills resumeUrl isPlaced isBlacklisted',
        populate: [
          { path: 'branch', select: 'name code' },
          { path: 'batch', select: 'year' }
        ]
      })
      .populate({
        path: 'job',
        populate: [
          { path: 'company', select: 'name' },
          { path: 'allowedBranches', select: 'name code' },
          { path: 'allowedBatches', select: 'year' }
        ]
      })
      .sort({ matchScore: -1 }); // Sort by highest score first
    res.json(applications);
  } catch (error) {
    res.status(500).json({ message: 'Server error', error: error.message });
  }
});

/**
 * @route POST /api/applications/job/:jobId/rescore
 * @desc Recalculate AI match scores for candidates of a job drive
 * @access Private (Admin only)
 */
router.post('/job/:jobId/rescore', protect, adminOnly, async (req, res) => {
  try {
    const { jobId } = req.params;
    const { force = false } = req.body || {};

    const job = await Job.findById(jobId);
    if (!job) return res.status(404).json({ message: 'Job not found' });

    const jobDescription = `${job.description || ''} ${(job.requirements || job.requiredSkills || []).join(' ')}`.trim();

    const query = { job: jobId };
    if (!force) {
      query.$or = [{ matchScore: null }, { matchScore: { $exists: false } }];
    }

    const applications = await Application.find(query).populate('user');
    let updatedCount = 0;

    for (const app of applications) {
      if (!app.user || !app.user.resumeUrl) continue;

      const filePath = getResumeFilePath(app.user.resumeUrl);
      if (!filePath || !fs.existsSync(filePath)) continue;

      try {
        const formData = new FormData();
        formData.append('file', fs.createReadStream(filePath));

        const parseRes = await fetch('http://localhost:8000/api/parse-pdf', {
          method: 'POST',
          body: formData,
        });

        if (!parseRes.ok) continue;
        const parseData = await parseRes.json();
        const resumeText = parseData.parsed_text;
        if (!resumeText) continue;

        const matchReq = await fetch('http://localhost:8000/api/match', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            resume_text: resumeText,
            job_description: jobDescription
          })
        });

        if (matchReq.ok) {
          const matchData = await matchReq.json();
          app.matchScore = matchData.match_score;
          app.aiFeedback = "Successfully matched using AI";
          await app.save();
          updatedCount++;
        }
      } catch (err) {
        console.error(`[Rescore Error for user ${app.user._id}]:`, err.message);
      }
    }

    // Return the updated full list of applications for this job
    const updatedApplications = await Application.find({ job: jobId })
      .populate({
        path: 'user',
        select: 'name email usn cgpa branch batch tenthMarks twelfthMarks activeBacklogs historyOfBacklogs skills resumeUrl isPlaced isBlacklisted',
        populate: [
          { path: 'branch', select: 'name code' },
          { path: 'batch', select: 'year' }
        ]
      })
      .populate({
        path: 'job',
        populate: [
          { path: 'company', select: 'name' },
          { path: 'allowedBranches', select: 'name code' },
          { path: 'allowedBatches', select: 'year' }
        ]
      })
      .sort({ matchScore: -1 });

    res.json({
      message: `Successfully recalculated scores for ${updatedCount} candidate(s).`,
      updatedCount,
      applications: updatedApplications
    });
  } catch (error) {
    console.error("Rescore route error:", error);
    res.status(500).json({ message: 'Server error', error: error.message });
  }
});

/**
 * @route GET /api/applications/my
 * @desc Get my applications
 * @access Private (Student only)
 */
router.get('/my', protect, async (req, res) => {
  try {
    const applications = await Application.find({ user: req.user.id })
      .populate({
        path: 'job',
        populate: { path: 'company', select: 'name' }
      });
    res.json(applications);
  } catch (error) {
    res.status(500).json({ message: 'Server error', error: error.message });
  }
});

/**
 * @route PUT /api/applications/:id/status
 * @desc Update application status
 * @access Private (Admin only)
 */
router.put('/:id/status', protect, adminOnly, async (req, res) => {
  try {
    const { status } = req.body;
    if (!status) return res.status(400).json({ message: 'Status is required' });

    const application = await Application.findById(req.params.id);

    if (!application) {
      return res.status(404).json({ message: 'Application not found' });
    }

    const normalizedStatus = status.toLowerCase();
    application.status = normalizedStatus;
    await application.save();

    // Resend Email Triggers
    if (normalizedStatus === 'shortlisted') {
      const student = await User.findById(application.user);
      const job = await Job.findById(application.job).populate('company');
      import('../utils/emailService.js').then(({ triggerShortlistEmail }) => {
        triggerShortlistEmail(student, job).catch(e => console.error('[Resend Shortlist Error]:', e));
      });
    }

    // If placed, update user's isPlaced status, currentCTC, and trigger placement congratulations
    if (normalizedStatus === 'placed') {
      const user = await User.findById(application.user);
      const job = await Job.findById(application.job).populate('company');
      if (user) {
        user.isPlaced = true;
        user.placedJob = application.job;
        if (job && job.ctc) {
          user.currentCTC = Math.max(user.currentCTC || 0, job.ctc);
        }
        await user.save();
      }

      // Feature 7: IIT-Style Policy Enforcement - One-Student-One-Job rule
      // Automatically deregister/withdraw from other ongoing applications that do not meet the Dream Company upgrade threshold (1.5x)
      const dreamThreshold = ((job?.ctc || user?.currentCTC || 0) * 1.5);
      const otherOngoingApps = await Application.find({
        user: application.user,
        _id: { $ne: application._id },
        status: { $in: ['applied', 'shortlisted'] }
      }).populate('job');

      for (const otherApp of otherOngoingApps) {
        if (otherApp.job && (otherApp.job.ctc || 0) < dreamThreshold) {
          otherApp.status = 'withdrawn';
          await otherApp.save();

          // Release/delete any scheduled interview slots for this candidate in the withdrawn job
          await InterviewSlot.deleteMany({
            candidate: application.user,
            job: otherApp.job._id
          });
        }
      }

      import('../utils/emailService.js').then(({ triggerPlacementCongratulationsEmail }) => {
        triggerPlacementCongratulationsEmail(user, job).catch(e => console.error('[Resend Placed Error]:', e));
      });
    }

    res.json(application);
  } catch (error) {
    res.status(500).json({ message: 'Server error', error: error.message });
  }
});

export default router;
