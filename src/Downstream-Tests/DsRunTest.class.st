Class {
	#name : 'DsRunTest',
	#superclass : 'DsJournalingTest',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsRunTest >> run: tests of: aClass [

	DefaultExecutionEnvironment beActiveDuring: [ (self runWith: #(  )) run: tests of: aClass with: (DsTestResult journal: journal) ]
]

{ #category : 'private' }
DsRunTest >> runWith: associations [

	^ DsRun request: associations asDictionary journal: journal
]

{ #category : 'tests' }
DsRunTest >> testChosenTests [

	| tests run names |
	tests := #( testError testPass testSkip ) collect: [ :each | DsSample selector: each ].
	run := self runWith: {
			       ('only' -> #( 'DsSample>>#testError' 'DsSample>>#testPass' )).
			       ('skip' -> #( 'DsSample>>#testError' )) }.
	names := run namesOf: tests.
	self assert: (run chosenOf: tests names: names) equals: { (tests at: 2) }
]

{ #category : 'tests' }
DsRunTest >> testMirrorAnswersTheProjectOfItsAddress [

	self assert: (IceGitRemote url: 'file:///mirrors/github.com/owner/project.git') projectPath equals: 'owner/project'
]

{ #category : 'tests' }
DsRunTest >> testMissingPackageIsWritten [

	(self runWith: #(  )) testPackagesOf: #( 'Downstream-Tests' 'NoSuchPackage*' ).
	self assert: (self eventsNamed: 'missing-package') size equals: 1.
	self assert: (self events first at: 'package') equals: 'NoSuchPackage*'
]

{ #category : 'tests' }
DsRunTest >> testResourceThatDoesNotStartIsAnErrorOfItsClass [

	| event |
	self run: { (DsSampleWithResource selector: #testPass) } of: DsSampleWithResource.
	self run: { (DsSample selector: #testPass) } of: DsSample.
	self assert: self eventNames asArray equals: #( 'suite' 'suite-error' 'suite' 'start' 'end' ).
	self assert: (self events first at: 'tests') equals: #( 'DsSampleWithResource(DsSample)>>#testPass' ).
	event := self events second.
	self assert: (event at: 'test') equals: 'DsSampleWithResource'.
	self assert: (event at: 'text') equals: 'no resource'
]

{ #category : 'tests' }
DsRunTest >> testResourceThatFailsCostsOnlyItsClass [
	"SUnit signals a failure for a resource that is not available, and an assertion in a set up does too. Neither is an `Error`."

	{
		DsAbsentResource.
		DsFailingResource } do: [ :resource |
			self setUp.
			DsSampleWithResource
				resources: { resource }
				during: [ self run: { (DsSampleWithResource selector: #testPass) } of: DsSampleWithResource ].
			self run: { (DsSample selector: #testPass) } of: DsSample.
			self assert: self eventNames asArray equals: #( 'suite' 'suite-error' 'suite' 'start' 'end' ).
			self assert: (self events second at: 'class') equals: 'TestFailure' ]
]

{ #category : 'tests' }
DsRunTest >> testSampleIsNoTestOfItsPackage [

	| tests |
	tests := (self runWith: #(  )) testsOf: { self class package }.
	tests do: [ :each | self deny: (each isKindOf: DsSample) ].
	self assert: (tests anySatisfy: [ :each | each class = self class ])
]

{ #category : 'tests' }
DsRunTest >> testSpiedMethodIsWrittenWhenItRuns [

	| run |
	run := self runWith: { ('spies' -> { (Dictionary new
			         at: 'class' put: 'DsSample';
			         at: 'selector' put: 'expectedFailures';
			         yourself) }) }.
	run spyDuring: [ DsSample new expectedFailures ].
	self assert: self eventNames asArray equals: #( 'hit' )
]

{ #category : 'tests' }
DsRunTest >> testSpiesLeavePrimitivesAlone [

	| run |
	run := self runWith: #(  ).
	self assert: (run canSpy: DsSample >> #testPass).
	self assert: (run canSpy: Exception >> #signalContext).
	self deny: (run canSpy: Object >> #basicAt:)
]

{ #category : 'tests' }
DsRunTest >> testTwoTestsWithOneNameGetTwoNames [

	| tests names |
	tests := {
		         (DsSample selector: #testPass).
		         (DsSample selector: #testPass) }.
	names := (self runWith: #(  )) namesOf: tests.
	self assert: (tests collect: [ :each | names at: each ]) equals: #( 'DsSample>>#testPass' 'DsSample>>#testPass 2' )
]

{ #category : 'tests' }
DsRunTest >> testWarningGoesOnAndIsWritten [

	| answer |
	answer := [
		          (Warning new messageText: 'old') signal.
		          3 ]
		          on: Warning
		          do: [ :e | (self runWith: #(  )) warned: e ].
	self assert: answer equals: 3.
	self assert: self eventNames asArray equals: #( 'warning' )
]
