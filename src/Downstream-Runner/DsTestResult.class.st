"
I run each test and write its result to the journal: before it starts, so that a test that hangs or kills the image is known by name, and when it ends, with the error and its stack.

A result is `passed`, `failure`, `error`, `timeout` or `skipped`. A test that is expected to fail is `passed` when it fails.

```smalltalk
DsSuite new
	addTests: MyTest buildSuite tests;
	run: (DsTestResult journal: aJournal)
```
"
Class {
	#name : 'DsTestResult',
	#superclass : 'TestResult',
	#instVars : [
		'journal',
		'names',
		'outcome'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsTestResult class >> journal: aJournal [

	^ self new
		  journal: aJournal;
		  yourself
]

{ #category : 'adding' }
DsTestResult >> addFailure: aTestCase [

	outcome := 'failure'.
	super addFailure: aTestCase
]

{ #category : 'adding' }
DsTestResult >> addSkip: aTestCase [

	outcome := 'skipped'.
	super addSkip: aTestCase
]

{ #category : 'private' }
DsTestResult >> caughtExceptions [
	"A halt opens a debugger in an image with a window. Here it is an error of the test."

	^ self class failure , self class skip , self class warning , self class error , Halt
]

{ #category : 'private' }
DsTestResult >> end: aTestCase from: start result: aString with: associations [

	| result |
	result := (aTestCase shouldPass or: [ aString = 'skipped' ])
		          ifTrue: [ aString ]
		          ifFalse: [
				          aString = 'passed'
					          ifTrue: [ 'failure' ]
					          ifFalse: [ 'passed' ] ].
	result = 'passed' ifTrue: [ self addPass: aTestCase ].
	journal event: 'end' with: {
			('test' -> (self nameOf: aTestCase)).
			('result' -> result).
			('ms' -> (Time millisecondsSince: start)) } , (result = 'passed'
			 ifTrue: [ #(  ) ]
			 ifFalse: [ associations ]).
	journal phase: 'between tests'
]

{ #category : 'initialization' }
DsTestResult >> initialize [

	super initialize.
	names := IdentityDictionary new
]

{ #category : 'accessing' }
DsTestResult >> journal: aJournal [

	journal := aJournal
]

{ #category : 'private' }
DsTestResult >> judge: anException of: aTestCase [
	"SUnit asks the exception what it means. A deprecation passes on from here: the test goes on."

	outcome := 'error'.
	(anException isKindOf: TestTookTooMuchTime) ifTrue: [ ^ outcome := 'timeout' ].
	(anException isKindOf: Halt) ifTrue: [ ^ self addError: aTestCase ].
	anException sunitAnnounce: aTestCase toResult: self
]

{ #category : 'accessing' }
DsTestResult >> nameOf: aTestCase [

	^ names at: aTestCase ifAbsent: [ aTestCase printString ]
]

{ #category : 'accessing' }
DsTestResult >> names: aDictionary [
	"The name of each test, which `DsTestNames` gave."

	names := aDictionary
]

{ #category : 'running' }
DsTestResult >> runCase: aTestCase [
	"As my superclass does, but the exception is at hand here, with the stack it was signalled in."

	| start |
	self started: aTestCase.
	start := Time millisecondClockValue.
	[
		aTestCase announce: TestCaseStarted withResult: self.
		aTestCase runCaseManaged.
		aTestCase announce: TestCaseEnded withResult: self.
		self
			end: aTestCase
			from: start
			result: 'passed'
			with: #(  ) ]
		on: self caughtExceptions
		do: [ :ex |
				self judge: ex of: aTestCase.
				self
					end: aTestCase
					from: start
					result: outcome
					with: (journal describe: ex).
				ex return ]
]

{ #category : 'private' }
DsTestResult >> started: aTestCase [

	| name |
	name := self nameOf: aTestCase.
	journal phase: name.
	journal event: 'start' with: { ('test' -> name) }
]
