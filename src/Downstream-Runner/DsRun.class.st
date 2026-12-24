"
I load one project in this image and run its tests, as a request tells me. I write what happens to a journal. I never decide what a result means: the program that compares two images does.

The request is a JSON file. See `docs/protocol.md` for its keys and for the events of the journal.

A project that Pharo itself contains, such as Spec, stays at the version of the image, because that version is a part of what is compared. For any other conflict the version that is asked for wins.

```smalltalk
DsRun runFile: '/run/request.json'
```
"
Class {
	#name : 'DsRun',
	#superclass : 'Object',
	#instVars : [
		'request',
		'journal',
		'stockUndeclared',
		'stockPackages',
		'stockProjects',
		'stockRepositories'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'accessing' }
DsRun class >> registeredProjects [
	"The projects that Metacello knows, so the ones that Pharo contains in an image that loaded nothing."

	^ MetacelloProjectRegistration registry registrations
]

{ #category : 'instance creation' }
DsRun class >> request: aDictionary journal: aJournal [

	^ self new
		  request: aDictionary;
		  journal: aJournal;
		  yourself
]

{ #category : 'running' }
DsRun class >> runFile: aString [
	"The whole life of an image that was started for one run. The image quits at the end, and saves itself first when the request says so."

	| request handler |
	request := STONJSON fromString: aString asFileReference contents.
	(File named: (request at: 'journal')) writeStreamDo: [ :binary |
			| journal |
			journal := DsJournal on: (ZnCharacterWriteStream on: binary encoding: 'utf8').
			handler := DsErrorHandler journal: journal.
			handler install.
			(self request: request journal: journal) run.
			handler uninstall ].
	Smalltalk snapshot: (request at: 'save' ifAbsent: [ false ]) andQuit: true
]

{ #category : 'private' }
DsRun >> addressOf: aRepository [

	^ [ aRepository origin url asString ]
		  on: Error
		  do: [ '' ]
]

{ #category : 'private' }
DsRun >> addressesOf: aCollection [
	"The address of the repository that each package came from, when it is one that the load brought."

	| addresses |
	addresses := Dictionary new.
	self newRepositories do: [ :repository |
			aCollection do: [ :each |
					(repository workingCopy includesPackageNamed: each name asString) ifTrue: [
						addresses at: each name asString put: (self addressOf: repository) ] ] ].
	^ addresses
]

{ #category : 'private' }
DsRun >> allMethods [

	^ self packages flatCollect: [ :each | each methods ]
]

{ #category : 'testing' }
DsRun >> canSpy: aCompiledMethod [
	"A primitive is left alone: the VM looks for it by its number. A method that only answers an instance variable or a constant has a number too, but the VM needs it for nothing."

	^ aCompiledMethod isPrimitive not or: [ aCompiledMethod isQuick ]
]

{ #category : 'loading' }
DsRun >> change: aDictionary [
	"Load a change to Pharo beside the project that is here already."

	| start change |
	journal phase: 'change'.
	start := Time millisecondClockValue.
	change := DsChange folder: (aDictionary at: 'folder') asFileReference.
	[
		(aDictionary at: 'unload') do: [ :each | change unload: each ].
		(aDictionary at: 'load') do: [ :each | change load: each ].
		change apply ]
		on: Warning , Deprecation
		do: [ :ex | self warned: ex ].
	journal event: 'changed' with: {
			('ms' -> (Time millisecondsSince: start)).
			('undeclared' -> (self newUndeclaredUsedBy: self allMethods)) }
]

{ #category : 'testing' }
DsRun >> chosenOf: tests names: names [

	| only skip |
	only := (self requestAt: 'only') ifNotNil: [ :list | list asSet ].
	skip := ((self requestAt: 'skip') ifNil: [ #(  ) ]) asSet.
	^ tests select: [ :each |
			  | name |
			  name := names at: each.
			  (only isNil or: [ only includes: name ]) and: [ (skip includes: name) not ] ]
]

{ #category : 'private' }
DsRun >> commits [
	"The commit of each repository that the load brought."

	^ self newRepositories
		  collect: [ :each |
				  OrderedDictionary new
					  at: 'name' put: each name asString;
					  at: 'url' put: (self addressOf: each);
					  at: 'commit' put: ([ each headCommit id asString ]
							   on: Error
							   do: [ '' ]);
					  yourself ]
		  as: Array
]

{ #category : 'testing' }
DsRun >> forSuiteOf: aClass do: aBlock [
	"To build a suite and to start its resources runs code of the project. A resource that is not available signals a failure, and a failure is no `Error`: whatever ends a test must end no more than this suite."

	^ aBlock
		  on: TestResult error , TestResult failure , TestResult skip , Halt
		  do: [ :e |
				  journal event: 'suite-error' with: { ('test' -> aClass name asString) } exception: e.
				  #(  ) ]
]

{ #category : 'accessing' }
DsRun >> journal: aJournal [

	journal := aJournal
]

{ #category : 'loading' }
DsRun >> load: aDictionary [

	| start placer |
	journal phase: 'load'.
	start := Time millisecondClockValue.
	placer := DsFilePlacer journal: journal files: (aDictionary at: 'files' ifAbsent: [ #(  ) ]).
	[ placer during: [ self metacelloFor: aDictionary ] ]
		on: Warning , Deprecation
		do: [ :ex | self warned: ex ].
	journal event: 'loaded' with: {
			('ms' -> (Time millisecondsSince: start)).
			('commits' -> self commits).
			('projects' -> self newProjects).
			('undeclared' -> (self newUndeclaredUsedBy: self newMethods)) }
]

{ #category : 'loading' }
DsRun >> metacelloFor: aDictionary [

	| metacello groups |
	metacello := Metacello new
		             baseline: (aDictionary at: 'baseline');
		             repository: (aDictionary at: 'repository');
		             onConflict: [ :ex :loaded :incoming | self resolve: ex loaded: loaded incoming: incoming ];
		             onUpgrade: [ :ex :loaded :incoming | self resolve: ex loaded: loaded incoming: incoming ];
		             onDowngrade: [ :ex :loaded :incoming | self resolve: ex loaded: loaded incoming: incoming ];
		             yourself.
	groups := aDictionary at: 'groups' ifAbsent: [ #(  ) ].
	groups ifEmpty: [ metacello load ] ifNotEmpty: [ metacello load: groups asArray ]
]

{ #category : 'testing' }
DsRun >> namesOf: tests [
	"Two tests can print the same, such as a test with parameters. The second gets a number."

	| names seen |
	names := IdentityDictionary new.
	seen := Bag new.
	tests do: [ :each |
			| name count |
			name := each printString.
			seen add: name.
			count := seen occurrencesOf: name.
			names at: each put: (count = 1
					 ifTrue: [ name ]
					 ifFalse: [
							 '{1} {2}' format: {
									 name.
									 count } ]) ].
	^ names
]

{ #category : 'private' }
DsRun >> newMethods [

	^ self newPackages flatCollect: [ :each | each methods ]
]

{ #category : 'private' }
DsRun >> newPackages [

	^ self packages reject: [ :each | stockPackages includes: each ]
]

{ #category : 'private' }
DsRun >> newProjects [
	"The baselines that the load brought, with the address each was asked for."

	^ (self class registeredProjects reject: [ :each | stockProjects includes: each projectName ])
		  collect: [ :each |
				  OrderedDictionary new
					  at: 'name' put: each projectName;
					  at: 'repository' put: (each projectSpec repositoryDescriptions ifEmpty: [ '' ] ifNotEmpty: [ :all | all first asString ]);
					  yourself ]
		  as: Array
]

{ #category : 'private' }
DsRun >> newRepositories [

	^ IceRepository registry reject: [ :each | stockRepositories includes: each ]
]

{ #category : 'private' }
DsRun >> newUndeclaredUsedBy: methods [
	"A name that nothing defines any more, with the methods that use it."

	^ (self undeclared reject: [ :each | stockUndeclared includes: each key ])
		  collect: [ :each |
				  OrderedDictionary new
					  at: 'name' put: each key asString;
					  at: 'users' put: (self usersOf: each in: methods);
					  yourself ]
		  as: Array
]

{ #category : 'private' }
DsRun >> packages [

	^ self class packageOrganizer packages
]

{ #category : 'private' }
DsRun >> projectRepository [
	"The repository that the request asks for, among those that the load brought."

	| asked |
	asked := ((self requestAt: 'load') at: 'repository') asLowercase.
	^ self newRepositories
		  detect: [ :each |
				  | names |
				  names := ((self addressOf: each) asLowercase withoutSuffix: '.git') substrings: '/:'.
				  names size > 1 and: [ asked includesSubstring: ('/' join: (names last: 2)) ] ]
		  ifNone: [ nil ]
]

{ #category : 'private' }
DsRun >> rememberStock [
	"What the image has before the project comes is not the project's."

	stockPackages := self packages asIdentitySet.
	stockProjects := self class registeredProjects collect: [ :each | each projectName ] as: Set.
	stockRepositories := IceRepository registry asIdentitySet.
	stockUndeclared := self undeclared collect: [ :each | each key ] as: Set
]

{ #category : 'private' }
DsRun >> replacedPackages [
	"The packages of Pharo that the project has in a repository of its own. The load can have put another version in their place."

	^ self packages select: [ :each |
			  (stockPackages includes: each) and: [
				  self newRepositories anySatisfy: [ :repository | repository workingCopy includesPackageNamed: each name asString ] ] ]
]

{ #category : 'accessing' }
DsRun >> request: aDictionary [

	request := aDictionary
]

{ #category : 'private' }
DsRun >> requestAt: aString [

	^ request at: aString ifAbsent: [ nil ]
]

{ #category : 'loading' }
DsRun >> resolve: anException loaded: aRegistration incoming: anotherRegistration [
	"What Pharo contains stays: its version belongs to the image, and the images are what is compared."

	| name isStock |
	name := aRegistration projectName.
	isStock := stockProjects includes: name.
	journal event: 'conflict' with: {
			('project' -> name).
			('kept' -> (isStock
				  ifTrue: [ 'image' ]
				  ifFalse: [ 'incoming' ])) }.
	^ isStock
		  ifTrue: [ anException useLoaded ]
		  ifFalse: [ anException useIncoming ]
]

{ #category : 'running' }
DsRun >> run [

	self start.
	(self requestAt: 'probes') ifNotNil: [ :probes | (DsProbe journal: journal) applyAll: probes ].
	(self requestAt: 'load') ifNotNil: [ :spec |
			self load: spec.
			self settle: 'after the load'.
			self writeInventory ].
	(self requestAt: 'change') ifNotNil: [ :spec |
			self change: spec.
			self settle: 'after the change' ].
	(self requestAt: 'packages') ifNotNil: [ :patterns |
			self runTestsOf: patterns.
			self settle: 'after the tests' ].
	journal event: 'finished'
]

{ #category : 'testing' }
DsRun >> run: tests of: aClass with: aResult [
	"One suite for each class, so that a test resource that does not start costs only the tests that need it. The journal has their names first, because none of them starts then."

	journal event: 'suite' with: { ('tests' -> (tests collect: [ :each | aResult nameOf: each ] as: Array)) }.
	self forSuiteOf: aClass do: [ (DsSuite new addTests: tests) run: aResult ]
]

{ #category : 'testing' }
DsRun >> runTestsOf: patterns [

	| tests names result |
	(self requestAt: 'timeLimit') ifNotNil: [ :seconds | TestCase defaultTimeLimitSecs: seconds ].
	tests := self testsOf: (self testPackagesOf: patterns).
	names := self namesOf: tests.
	tests := self chosenOf: tests names: names.
	journal event: 'tests' with: { ('count' -> tests size) }.
	result := (DsTestResult journal: journal) names: names.
	self spyDuring: [
			(self sorted: (tests collect: [ :each | each class ] as: IdentitySet)) do: [ :class |
				self run: (tests select: [ :each | each class == class ]) of: class with: result ] ]
]

{ #category : 'running' }
DsRun >> settle: aString [
	"A process that the load or a test has started gets the time to fail."

	journal phase: aString.
	(Delay forSeconds: ((self requestAt: 'settle') ifNil: [ 3 ])) wait
]

{ #category : 'private' }
DsRun >> sorted: classes [

	^ classes asArray sort: [ :a :b | a name < b name ]
]

{ #category : 'testing' }
DsRun >> spies [

	| methods |
	methods := ((self requestAt: 'spies') ifNil: [ #(  ) ]) collect: [ :each |
			           (DsProbe classNamed: (each at: 'class')) ifNotNil: [ :class |
				           class compiledMethodAt: (each at: 'selector') asSymbol ifAbsent: [ nil ] ] ].
	^ ((methods reject: [ :each | each isNil ]) select: [ :each | self canSpy: each ]) asArray collect: [ :each | self spyOn: each ]
]

{ #category : 'testing' }
DsRun >> spyDuring: aBlock [
	"Tell which of the methods that the change touches the tests go through."

	| spies |
	spies := self spies.
	spies do: [ :each | each dsInstall ].
	aBlock ensure: [ spies do: [ :each | each dsRemove ] ]
]

{ #category : 'testing' }
DsRun >> spyOn: aCompiledMethod [
	"The name is made before the spy is there, so that a hit does as little as it can."

	| name |
	name := '{1}>>{2}' format: {
			        aCompiledMethod methodClass name.
			        aCompiledMethod selector }.
	^ DsSpy
		  on: aCompiledMethod
		  do: [ journal event: 'hit' with: { ('method' -> name) } ]
]

{ #category : 'running' }
DsRun >> start [

	self rememberStock.
	journal event: 'started' with: {
			('pharo' -> SystemVersion current asString).
			('vm' -> Smalltalk vm version asString) }
]

{ #category : 'testing' }
DsRun >> testPackagesOf: patterns [
	"A pattern that matches nothing is written down: a package that no longer loads would pass unseen."

	^ (patterns flatCollect: [ :pattern |
			   | found |
			   found := self packages select: [ :each | pattern match: each name asString ].
			   found ifEmpty: [ journal event: 'missing-package' with: { ('package' -> pattern) } ].
			   found ]) asSet
]

{ #category : 'testing' }
DsRun >> testsIn: aTest [

	^ (aTest isKindOf: TestSuite)
		  ifTrue: [ aTest tests flatCollect: [ :each | self testsIn: each ] ]
		  ifFalse: [ { aTest } ]
]

{ #category : 'testing' }
DsRun >> testsOf: aCollection [

	| classes |
	classes := (aCollection flatCollect: [ :each | each definedClasses ] as: OrderedCollection) select: [ :each |
		           each isTestCase and: [ each isAbstract not ] ].
	^ (self sorted: classes) flatCollect: [ :each | self testsOfClass: each ]
]

{ #category : 'testing' }
DsRun >> testsOfClass: aClass [

	^ self forSuiteOf: aClass do: [ self testsIn: aClass buildSuite ]
]

{ #category : 'private' }
DsRun >> undeclared [

	^ Undeclared associations
]

{ #category : 'private' }
DsRun >> usersOf: aVariable in: methods [

	| users |
	users := methods select: [ :each | each hasLiteral: aVariable ].
	^ (users
		   collect: [ :each |
				   '{1}>>{2}' format: {
						   each methodClass name.
						   each selector } ]
		   as: Array) sort
]

{ #category : 'loading' }
DsRun >> warned: anException [
	"A load without anybody to answer goes on after a warning, as `metacello install` does."

	(anException isKindOf: Deprecation) ifTrue: [ ^ anException resume ].
	journal event: 'warning' with: #(  ) exception: anException.
	anException resume
]

{ #category : 'running' }
DsRun >> writeInventory [

	(self requestAt: 'inventory') ifNotNil: [ :path |
			| packages |
			packages := self newPackages , self replacedPackages.
			path asFileReference writeStreamDo: [ :s |
					(DsCatalogue on: s)
						packages: packages;
						withUses;
						writePackagesFrom: (self addressesOf: packages);
						write.
					self writeUnloadedOn: s ] ]
]

{ #category : 'running' }
DsRun >> writeUnloadedOn: aStream [

	self projectRepository ifNotNil: [ :repository |
			(DsSourceCatalogue on: aStream)
				writeUnloadedPackagesOf: repository
				baseline: (self class environment classNamed: 'BaselineOf' , ((self requestAt: 'load') at: 'baseline')) ]
]
