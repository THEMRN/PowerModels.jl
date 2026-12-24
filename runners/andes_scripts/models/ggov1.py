"""
GGOV1 general governor/turbine model.
"""

from andes.core import Algeb, ConstService, ExtAlgeb, ExtService, NumParam
from andes.core.block import (DeadBand1, GainLimiter, Integrator, IntegratorAntiWindup, Lag, LeadLag,
                              LVGate, Washout,)
from andes.core.discrete import HardLimiter, Switcher
from andes.models.governor.tgbase import TGBase, TGBaseData


class GGOV1Data(TGBaseData):
    """
    Data for governor GGOV1.

    The PSS/E parameter `Trate` is `Tn` of the base class. The valve stroke and the fuel flow are in
    per unit of the full stroke, which the model carries on the system base like a power.
    """

    def __init__(self):
        super().__init__()
        self.Rselect = NumParam(info='Feedback signal for governor droop: 1-electrical power, '
                                     '0-none (isochronous), -1-valve stroke, -2-governor output',
                                tex_name='R_{select}',
                                default=1,
                                )
        self.Fswitch = NumParam(info='Fuel source flag: 0-fuel flow independent of speed, '
                                     '1-fuel flow proportional to speed',
                                tex_name='F_{switch}',
                                default=0,
                                )
        self.R = NumParam(info='Permanent droop (mach. base default)',
                          tex_name='R',
                          default=0.04,
                          unit='p.u.',
                          ipower=True,
                          )
        self.Tpelec = NumParam(info='Electrical power transducer time constant',
                               tex_name='T_{pelec}',
                               default=1.0,
                               unit='s',
                               )
        self.maxerr = NumParam(info='Maximum value for speed error signal',
                               tex_name='e_{max}',
                               default=0.05,
                               unit='p.u.',
                               )
        self.minerr = NumParam(info='Minimum value for speed error signal',
                               tex_name='e_{min}',
                               default=-0.05,
                               unit='p.u.',
                               )
        self.Kpgov = NumParam(info='Governor proportional gain',
                              tex_name='K_{pgov}',
                              default=10.0,
                              unit='p.u.',
                              power=True,
                              )
        self.KIgov = NumParam(info='Governor integral gain',
                              tex_name='K_{igov}',
                              default=2.0,
                              unit='p.u./s',
                              power=True,
                              )
        self.Kdgov = NumParam(info='Governor derivative gain',
                              tex_name='K_{dgov}',
                              default=0.0,
                              unit='p.u.*s',
                              power=True,
                              )
        self.Tdgov = NumParam(info='Governor derivative controller time constant',
                              tex_name='T_{dgov}',
                              default=1.0,
                              unit='s',
                              )
        self.VMAX = NumParam(info='Maximum valve position limit',
                             tex_name='V_{max}',
                             default=1.0,
                             unit='p.u.',
                             power=True,
                             )
        self.VMIN = NumParam(info='Minimum valve position limit',
                             tex_name='V_{min}',
                             default=0.15,
                             unit='p.u.',
                             power=True,
                             )
        self.Tact = NumParam(info='Actuator time constant',
                             tex_name='T_{act}',
                             default=0.5,
                             unit='s',
                             non_zero=True,
                             )
        self.Kturb = NumParam(info='Turbine gain',
                              tex_name='K_{turb}',
                              default=1.5,
                              non_zero=True,
                              )
        self.Wfnl = NumParam(info='No load fuel flow',
                             tex_name='W_{fnl}',
                             default=0.2,
                             unit='p.u.',
                             power=True,
                             )
        self.Tb = NumParam(info='Turbine lag time constant',
                           tex_name='T_b',
                           default=0.1,
                           unit='s',
                           )
        self.Tc = NumParam(info='Turbine lead time constant',
                           tex_name='T_c',
                           default=0.0,
                           unit='s',
                           )
        self.Teng = NumParam(info='Transport lag time constant for diesel engine',
                             tex_name='T_{eng}',
                             default=0.0,
                             unit='s',
                             )
        self.Tfload = NumParam(info='Load limiter time constant',
                               tex_name='T_{fload}',
                               default=3.0,
                               unit='s',
                               )
        self.Kpload = NumParam(info='Load limiter proportional gain for PI controller',
                               tex_name='K_{pload}',
                               default=2.0,
                               )
        self.KIload = NumParam(info='Load limiter integral gain for PI controller',
                               tex_name='K_{iload}',
                               default=0.67,
                               unit='1/s',
                               )
        self.Ldref = NumParam(info='Load limiter reference value',
                              tex_name='L_{dref}',
                              default=1.0,
                              unit='p.u.',
                              power=True,
                              )
        self.Dm = NumParam(info='Mechanical damping coefficient (>0), or speed exponent '
                                'of the exhaust temperature (<0)',
                           tex_name='D_m',
                           default=0.0,
                           unit='p.u.',
                           )
        self.Ropen = NumParam(info='Maximum valve opening rate',
                              tex_name='R_{open}',
                              default=0.1,
                              unit='p.u./s',
                              power=True,
                              )
        self.Rclose = NumParam(info='Maximum valve closing rate (negative)',
                               tex_name='R_{close}',
                               default=-0.1,
                               unit='p.u./s',
                               power=True,
                               )
        self.KImw = NumParam(info='Power controller (reset) gain',
                             tex_name='K_{imw}',
                             default=0.0,
                             unit='p.u./s',
                             ipower=True,
                             )
        self.Aset = NumParam(info='Acceleration limiter setpoint, 0 to disable',
                             tex_name='A_{set}',
                             default=0.01,
                             unit='p.u./s',
                             )
        self.Ka = NumParam(info='Acceleration limiter gain, 0 to disable',
                           tex_name='K_a',
                           default=10.0,
                           unit='p.u.',
                           power=True,
                           )
        self.Ta = NumParam(info='Acceleration limiter time constant',
                           tex_name='T_a',
                           default=0.1,
                           unit='s',
                           non_zero=True,
                           )
        self.db = NumParam(info='Speed governor deadband',
                           tex_name='d_b',
                           default=0.0,
                           unit='p.u.',
                           non_negative=True,
                           )
        self.Tsa = NumParam(info='Temperature detection lead time constant',
                            tex_name='T_{sa}',
                            default=4.0,
                            unit='s',
                            )
        self.Tsb = NumParam(info='Temperature detection lag time constant',
                            tex_name='T_{sb}',
                            default=5.0,
                            unit='s',
                            )
        self.Rup = NumParam(info='Maximum rate of load limit increase (not in use)',
                            tex_name='R_{up}',
                            default=99.0,
                            unit='p.u./s',
                            )
        self.Rdown = NumParam(info='Maximum rate of load limit decrease (not in use)',
                              tex_name='R_{down}',
                              default=-99.0,
                              unit='p.u./s',
                              )

        # not a PSS/E parameter
        self.DELT = NumParam(info='Time constant standing for one PSS/E time step in the acceleration limiter',
                             tex_name=r'\Delta_t',
                             default=1 / 240,
                             unit='s',
                             non_zero=True,
                             )


class GGOV1Model(TGBase):
    """
    Implement GGOV1 model.
    """

    def __init__(self, system, config):
        TGBase.__init__(self, system, config)

        self.SWR = Switcher(u=self.Rselect, options=[1, 0, -1, -2], tex_name='SW_{R}', cache=True)
        self.SWF = Switcher(u=self.Fswitch, options=[0, 1], tex_name='SW_{F}', cache=True)

        # --- electrical power input ---
        self.Pe = ExtAlgeb(src='Pe',
                           model='SynGen',
                           indexer=self.syn,
                           tex_name='P_e',
                           info='Electrical power of the generator',
                           unit='p.u.',
                           )
        self.Pe0 = ExtService(src='Pe',
                              model='SynGen',
                              indexer=self.syn,
                              tex_name='P_{e0}',
                              info='Initial electrical power',
                              )

        # --- initial values and flags ---
        self.fsr0 = ConstService(v_str='ue * (tm0 / Kturb + Wfnl) + (1 - ue) * VMIN',
                                 tex_name='f_{sr0}',
                                 info='Initial fuel stroke, VMIN if offline',
                                 )
        # the load reference is the droop times the initial value of the feedback signal
        self.pref0.v_str = 'SWR_s0 * Pe0 + (SWR_s2 + SWR_s3) * ue * (tm0 / Kturb + Wfnl)'
        self.pmwset = ConstService(v_str='Pe0',
                                   tex_name='P_{mwset}',
                                   info='Supervisory load controller setpoint',
                                   )
        self.ndb = ConstService(v_str='-db', tex_name='-d_b')
        self.zdb = ConstService(v_str='Indicator(db > 0)',
                                tex_name='z_{db}',
                                info='Flag for a nonzero deadband',
                                )
        self.zKpg = ConstService(v_str='Indicator(Kpgov > 0)',
                                 tex_name='z_{Kpgov}',
                                 info='Flag for governor integrator tracking',
                                 )
        self.zKpl = ConstService(v_str='Indicator(Kpload > 0)',
                                 tex_name='z_{Kpload}',
                                 info='Flag for load limiter integrator tracking',
                                 )
        self.zacc = ConstService(v_str='Indicator(Ka > 0) * Indicator(Aset > 0)',
                                 tex_name='z_{acc}',
                                 info='Flag for an active acceleration limiter',
                                 )
        self.KTg = ConstService(v_str='zKpg * KIgov / (Kpgov + 1 - zKpg)',
                                tex_name='K_{igov}/K_{pgov}',
                                info='Tracking gain of the governor integrator',
                                )
        self.KTl = ConstService(v_str='zKpl * KIload / (Kpload + 1 - zKpl)',
                                tex_name='K_{iload}/K_{pload}',
                                info='Tracking gain of the load limiter integrator',
                                )
        self.iTact = ConstService(v_str='1 / Tact', tex_name='1/T_{act}')
        # full stroke (1.0 on the turbine base), or the initial stroke where VMAX was raised to it
        self.ftmax = ConstService(v_str='Indicator(fsr0 > Sn / sys_mva) * fsr0 + '
                                        'Indicator(fsr0 <= Sn / sys_mva) * Sn / sys_mva',
                                  tex_name='f_{srt,max}',
                                  info='Upper limit of the load limiter output',
                                  )
        # `Dm` damps the turbine power if positive, and is a speed exponent if negative
        self.Dmp = ConstService(v_str='Indicator(Dm > 0) * Dm * Sn / sys_mva',
                                tex_name='D_{m}^{+}',
                                info='Turbine damping coefficient on system base',
                                )
        self.Dmn = ConstService(v_str='Indicator(Dm < 0) * Dm',
                                tex_name='D_{m}^{-}',
                                info='Speed exponent of the exhaust temperature',
                                )
        # first-order Pade approximation of the transport lag, bypassed for Teng = 0
        self.Teh = ConstService(v_str='Teng / 2', tex_name='T_{eng}/2')
        self.Tehn = ConstService(v_str='-Teng / 2', tex_name='-T_{eng}/2')

        # --- speed error with droop feedback ---
        self.pref = Algeb(info='Reference power input',
                          tex_name='P_{ref}',
                          v_str='pref0 * R',
                          e_str='pref0 * R - pref',
                          )
        self.wd = Algeb(info='Generator speed deviation',
                        unit='p.u.',
                        tex_name=r'\omega_{dev}',
                        v_str='0',
                        e_str='ue * (omega - wref) - wd',
                        )
        self.PEL = Lag(u=self.Pe, T=self.Tpelec, K=1,
                       info='Electrical power transducer',
                       )
        self.IMW = Integrator(u='ue * (pmwset - PEL_y)', T=1, K=self.KImw,
                              y0='0',
                              info='Supervisory load controller',
                              )
        self.es = Algeb(info='Speed error before the deadband',
                        unit='p.u.',
                        tex_name='e_{s}',
                        v_str='0',
                        e_str='ue * (pref + paux + IMW_y - wd - '
                              'R * (SWR_s0 * PEL_y + SWR_s2 * VAL_y + SWR_s3 * fsl)) - es',
                        )
        self.DB = DeadBand1(u=self.es, center=0.0, lower=self.ndb, upper=self.db,
                            info='Speed governor deadband',
                            )
        # `DB` has a zero slope at zero error, so it is passed by if there is no deadband
        self.EL = GainLimiter(u='zdb * DB_y + (1 - zdb) * es', K=1, R=1,
                              lower=self.minerr, upper=self.maxerr,
                              info='Speed error limiter',
                              )

        # --- governor PID ---
        self.WD = Washout(u=self.EL_y, T=self.Tdgov, K=self.Kdgov,
                          info='Governor derivative control',
                          )
        # follows the fuel command, which makes it the integral of KIgov * EL_y while the governor is selected
        self.IG = IntegratorAntiWindup(u='ue * (KTg * (fsr - IG_y) + (1 - zKpg) * KIgov * EL_y)',
                                       T=1, K=1,
                                       y0='fsr0',
                                       lower=self.VMIN, upper=self.VMAX,
                                       info='Governor integral control',
                                       )
        self.fsrn = Algeb(info='Output of governor PID control',
                          unit='p.u.',
                          tex_name='f_{srn}',
                          v_str='Kpgov * EL_y + WD_y + IG_y',
                          e_str='Kpgov * EL_y + WD_y + IG_y - fsrn',
                          )

        # --- load limiter ---
        self.TLL = LeadLag(u='wf * (ue * omega + 1 - ue) ** Dmn', T1=self.Tsa, T2=self.Tsb,
                           info='Temperature detection lead-lag',
                           )
        self.TLG = Lag(u=self.TLL_y, T=self.Tfload, K=1,
                       info='Turbine load limiter measurement',
                       )
        # the states start from the initial power, also if a valve limit holds the initial fuel stroke
        self.TLL_x.v_str = self.TLL_y.v_str = self.TLG_y.v_str = 'fsr0'
        self.et = Algeb(info='Load limiter error',
                        unit='p.u.',
                        tex_name='e_{t}',
                        v_str='ue * (Ldref / Kturb + Wfnl - fsr0)',
                        e_str='ue * (Ldref / Kturb + Wfnl - TLG_y) - et',
                        )
        self.IL = IntegratorAntiWindup(u='ue * (KTl * (fsr - IL_y) + (1 - zKpl) * KIload * et)',
                                       T=1, K=1,
                                       y0='zKpl * fsr0 + (1 - zKpl) * VMAX',
                                       lower=self.VMIN, upper=self.VMAX,
                                       info='Turbine load limiter integral control',
                                       )
        self.LTL = GainLimiter(u='Kpload * et + IL_y', K=1, R=1,
                               lower=self.VMIN, upper=self.ftmax,
                               no_lower=True, allow_adjust=False,
                               info='Load limiter output limit',
                               )
        self.fsrt = Algeb(info='Output of load limiter PI control',
                          unit='p.u.',
                          tex_name='f_{srt}',
                          v_str='LTL_y',
                          e_str='LTL_y - fsrt',
                          )

        # --- acceleration limiter ---
        self.WA = Washout(u=self.wd, T=self.Ta, K=1,
                          info='Acceleration control',
                          )
        # PSS/E adds to the low value select output of the previous time step
        self.LGS = Lag(u='fsl', T=self.DELT, K=1,
                       info='Low value select output of the previous step',
                       )
        self.fsra = Algeb(info='Output of acceleration limiter',
                          unit='p.u.',
                          tex_name='f_{sra}',
                          v_str='zacc * (fsr0 + Ka * DELT * Aset) + (1 - zacc) * 9999',
                          e_str='zacc * (LGS_y + Ka * DELT * (Aset - WA_y)) + (1 - zacc) * 9999 - fsra',
                          )

        # --- low value select ---
        # each gate compares algebraic variables, because `LVGate.y` is updated only once per time step
        self.LVG1 = LVGate(u1=self.fsrn, u2=self.fsrt,
                           info='LVGate of governor and load limiter',
                           )
        self.fsnt = Algeb(info='Lower of governor and load limiter output',
                          unit='p.u.',
                          tex_name='f_{snt}',
                          v_str='LVG1_y',
                          e_str='LVG1_y - fsnt',
                          )
        self.LVG2 = LVGate(u1=self.fsnt, u2=self.fsra,
                           info='LVGate with the acceleration limiter',
                           )
        self.fsl = Algeb(info='Low value select output',
                         unit='p.u.',
                         tex_name='f_{sl}',
                         v_str='LVG2_y',
                         e_str='LVG2_y - fsl',
                         )
        self.FSL = HardLimiter(u=self.fsl, lower=self.VMIN, upper=self.VMAX,
                               info='Fuel command limiter',
                               )
        self.fsr = Algeb(info='Fuel command to the valve',
                         unit='p.u.',
                         tex_name='f_{sr}',
                         v_str='FSL_zi * fsl + FSL_zl * VMIN + FSL_zu * VMAX',
                         e_str='FSL_zi * fsl + FSL_zl * VMIN + FSL_zu * VMAX - fsr',
                         )

        # --- valve and turbine ---
        # `ue * omega + 1 - ue` is the speed, or 1 for an offline generator, whose `omega` is zero
        self.SV = GainLimiter(u='ue * (fsr - VAL_y)', K=self.iTact, R=1,
                              lower=self.Rclose, upper=self.Ropen,
                              info='Valve speed limiter',
                              )
        self.VAL = IntegratorAntiWindup(u=self.SV_y, T=1, K=1,
                                        y0='fsr',
                                        lower=self.VMIN, upper=self.VMAX,
                                        info='Turbine actuator',
                                        )
        self.wf = Algeb(info='Fuel flow',
                        unit='p.u.',
                        tex_name='w_{f}',
                        v_str='VAL_y * (SWF_s0 + SWF_s1 * (ue * omega + 1 - ue))',
                        e_str='VAL_y * (SWF_s0 + SWF_s1 * (ue * omega + 1 - ue)) - wf',
                        )
        self.DLY = LeadLag(u='ue * Kturb * (wf - Wfnl)', T1=self.Tehn, T2=self.Teh,
                           info='Engine transport lag',
                           )
        self.LL = LeadLag(u=self.DLY_y, T1=self.Tc, T2=self.Tb,
                          info='Turbine lead-lag',
                          )
        self.DLY_x.v_str = self.DLY_y.v_str = self.LL_x.v_str = self.LL_y.v_str = 'ue * tm0'
        self.pout.e_str = 'ue * (LL_y - Dmp * wd) - pout'


class GGOV1(GGOV1Data, GGOV1Model):
    """
    GGOV1 general governor/turbine model.

    Implements the PSS/E GGOV1 model [1]. The names of the states in the PSS/E model are ``PEL_y`` (K),
    ``WD_x`` (K+1), ``IG_y`` (K+2), ``VAL_y`` (K+3), ``LL_x`` (K+4), ``TLG_y`` (K+5), ``IL_y`` (K+6),
    ``IMW_y`` (K+7), ``WA_x`` (K+8) and ``TLL_x`` (K+9).

    The PSS/E block diagram leaves out the tracking logic of the two PI controllers. The logic here is
    that found by OpenIPSL from PSS/E 36.2 simulations [2], [3]:

    - Both integrators follow the fuel command ``fsr`` with the time constant ``Kp/Ki``. If ``Kp`` is
      zero, the integrator is a plain one, and that of the load limiter starts at ``VMAX``.
    - The acceleration limiter adds ``Ka * DELT * (Aset - acceleration)`` to the low value select output
      of the previous time step, taken before the valve limits. Here, the previous step is a lag with the
      time constant ``DELT``, so the fuel command moves at the rate ``Ka * (Aset - acceleration)`` while
      the limiter is selected. The trapezoidal method reproduces the PSS/E recursion if ``DELT`` is half
      of the simulation time step. The limiter is disabled by ``Ka = 0`` or ``Aset = 0``.
    - The feedback of the governor output (``Rselect = -2``) is taken before the valve limits.

    Notes
    -----
    - ``Tn`` is `Trate` in PSS/E. If it is zero, the generator rating is the base.
    - The transport lag ``Teng`` is a first-order Pade approximation. PSS/E uses a table of at most 12
      time steps.
    - ``Rup`` and ``Rdown`` are not in the PSS/E block diagram and are ignored.
    - If the initial fuel stroke is above ``VMAX``, ANDES raises ``VMAX`` to it. PSS/E closes the valve to
      ``VMAX`` instead, which can be selected with ``ss.GGOV1.config.adjust_upper = 0``.

    Reference:

    [1] Siemens PTI, PSS/E 36.5 Model Library, Section 7.12.

    [2] OpenIPSL, "GGOV1, GGOV1DU: speed counted once, PI integrators that track the low value select",
    [Online], Available: https://github.com/OpenIPSL/OpenIPSL/pull/491

    [3] OpenIPSL, "GGOV1, GGOV1DU: the acceleration limiter starts from the step before", [Online],
    Available: https://github.com/OpenIPSL/OpenIPSL/pull/500
    """

    def __init__(self, system, config):
        GGOV1Data.__init__(self)
        GGOV1Model.__init__(self, system, config)
