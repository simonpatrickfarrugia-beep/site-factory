/** Template registry. A route names its template; the catch-all page renders it. */
import Home from './Home.astro';
import OriginalFilms from './OriginalFilms.astro';
import Movie from './Movie.astro';
import FreeFilms from './FreeFilms.astro';
import Collection from './Collection.astro';
import Discover from './Discover.astro';
import Browse from './Browse.astro';
import Watch from './Watch.astro';
import Page from './Page.astro';
import Dashboard from './Dashboard.astro';
import Hq from './Hq.astro';
import HqAnswers from './HqAnswers.astro';
import HqTraffic from './HqTraffic.astro';
import HqWallpaper from './HqWallpaper.astro';
import VicHome from './vic/VicHome.astro';
import VicTowns from './vic/Towns.astro';
import VicTown from './vic/Town.astro';
import VicTownSection from './vic/TownSection.astro';
import VicCollection from './vic/VicCollection.astro';
import VicPage from './vic/VicPage.astro';
import VicPartners from './vic/VicPartners.astro';
import VicLoop from './vic/VicLoop.astro';
import VicLoops from './vic/VicLoops.astro';
import ChcHome from './chc/Home.astro';
import ChcService from './chc/Service.astro';
import ChcSteps from './chc/Steps.astro';
import ChcPage from './chc/Page.astro';
import ChcFaq from './chc/Faq.astro';
import ChcContact from './chc/Contact.astro';
import ChcJobFinder from './chc/JobFinder.astro';
import ChcJournal from './chc/Journal.astro';
import ChcResumeBuilder from './chc/ResumeBuilder.astro';
import ChcCoverLetter from './chc/CoverLetter.astro';
import ChcClinics from './chc/Clinics.astro';
import VicBundle from './vic/VicBundle.astro';
import VicBundles from './vic/VicBundles.astro';
import VicTripBuilder from './vic/VicTripBuilder.astro';
import SlHome from './sl/SlHome.astro';
import SlGuide from './sl/SlGuide.astro';
import SlPolicy from './sl/SlPolicy.astro';
import SlEnquiry from './sl/SlEnquiry.astro';
import SlPage from './sl/SlPage.astro';
import TaHome from './ta/TaHome.astro';
import TaBuilder from './ta/TaBuilder.astro';
import TaCompare from './ta/TaCompare.astro';
import TaPage from './ta/TaPage.astro';
import TaQuiz from './ta/TaQuiz.astro';
import TaHelp from './ta/TaHelp.astro';
import DmHome from './dm/DmHome.astro';
import DmStores from './dm/DmStores.astro';
import DmCategory from './dm/DmCategory.astro';
import DmStore from './dm/DmStore.astro';
import DmStill from './dm/DmStill.astro';
import DmSale from './dm/DmSale.astro';
import DmPage from './dm/DmPage.astro';
import PcCalc from './pc/PcCalc.astro';
import PcMortgage from './pc/PcMortgage.astro';
import PcLoan from './pc/PcLoan.astro';
import PcSalary from './pc/PcSalary.astro';
import PcSalaries from './pc/PcSalaries.astro';
import PcGuide from './pc/PcGuide.astro';
import PcPage from './pc/PcPage.astro';
import SstHome from './sst/SstHome.astro';
import SstReport from './sst/SstReport.astro';
import SstReports from './sst/SstReports.astro';
import SstDestinations from './sst/SstDestinations.astro';
import SstDestination from './sst/SstDestination.astro';
import SstPage from './sst/SstPage.astro';
import SstContact from './sst/SstContact.astro';

import BwHome from './bw/BwHome.astro';
import BwVisitors from './bw/BwVisitors.astro';
import BwBuild from './bw/BwBuild.astro';
import BwSpecies from './bw/BwSpecies.astro';
import BwPage from './bw/BwPage.astro';

import ImnHome from './imn/ImnHome.astro';
import ImnPricing from './imn/ImnPricing.astro';
import ImnSites from './imn/ImnSites.astro';
import ImnDashboard from './imn/ImnDashboard.astro';
import ImnStart from './imn/ImnStart.astro';
import ImnContact from './imn/ImnContact.astro';
import ImnPage from './imn/ImnPage.astro';
import ImnTerms from './imn/ImnTerms.astro';
import ImnGuide from './imn/ImnGuide.astro';
import ImnWelcome from './imn/ImnWelcome.astro';
import LabPage from './labs/LabPage.astro';
import LabIndex from './labs/LabIndex.astro';

export const templates = {
  home: Home,
  originalFilms: OriginalFilms,
  movie: Movie,
  freeFilms: FreeFilms,
  collection: Collection,
  discover: Discover,
  browse: Browse,
  watch: Watch,
  page: Page,
  dashboard: Dashboard,
  hq: Hq,
  hqAnswers: HqAnswers,
  hqTraffic: HqTraffic,
  hqWallpaper: HqWallpaper,
  vicHome: VicHome,
  vicTowns: VicTowns,
  vicTown: VicTown,
  vicTownSection: VicTownSection,
  vicCollection: VicCollection,
  vicPage: VicPage,
  vicPartners: VicPartners,
  vicLoop: VicLoop,
  vicLoops: VicLoops,
  chcHome: ChcHome,
  chcService: ChcService,
  chcSteps: ChcSteps,
  chcPage: ChcPage,
  chcFaq: ChcFaq,
  chcContact: ChcContact,
  chcJobFinder: ChcJobFinder,
  chcJournal: ChcJournal,
  chcResumeBuilder: ChcResumeBuilder,
  chcCoverLetter: ChcCoverLetter,
  chcClinics: ChcClinics,
  vicBundle: VicBundle,
  vicBundles: VicBundles,
  vicTripBuilder: VicTripBuilder,
  slHome: SlHome,
  slGuide: SlGuide,
  slPolicy: SlPolicy,
  slEnquiry: SlEnquiry,
  slPage: SlPage,
  taHome: TaHome,
  taBuilder: TaBuilder,
  taCompare: TaCompare,
  taPage: TaPage,
  taQuiz: TaQuiz,
  taHelp: TaHelp,
  dmHome: DmHome,
  dmStores: DmStores,
  dmCategory: DmCategory,
  dmStore: DmStore,
  dmStill: DmStill,
  dmSale: DmSale,
  dmPage: DmPage,
  pcCalc: PcCalc,
  pcMortgage: PcMortgage,
  pcLoan: PcLoan,
  pcSalary: PcSalary,
  pcSalaries: PcSalaries,
  pcGuide: PcGuide,
  pcPage: PcPage,
  sstHome: SstHome,
  sstReport: SstReport,
  sstReports: SstReports,
  sstDestinations: SstDestinations,
  sstDestination: SstDestination,
  sstPage: SstPage,
  sstContact: SstContact,
  bwHome: BwHome,
  bwVisitors: BwVisitors,
  bwBuild: BwBuild,
  bwSpecies: BwSpecies,
  bwPage: BwPage,
  imnHome: ImnHome,
  imnPricing: ImnPricing,
  imnSites: ImnSites,
  imnDashboard: ImnDashboard,
  imnStart: ImnStart,
  imnContact: ImnContact,
  imnPage: ImnPage,
  imnTerms: ImnTerms,
  imnGuide: ImnGuide,
  imnWelcome: ImnWelcome,
  labPage: LabPage,
  labIndex: LabIndex,
};
