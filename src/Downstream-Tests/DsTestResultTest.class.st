Class {
	#name : 'DsTestResultTest',
	#superclass : 'DsJournalingTest',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsTestResultTest >> resultOf: aSelector [
	"Run one test of the sample and answer what was written about its end. The environment of this test would keep the errors of the sample for itself."

	| suite |
	suite := DsSuite new
		         addTest: (DsSample selector: aSelector);
		         yourself.
	DefaultExecutionEnvironment beActiveDuring: [ suite run: (DsTestResult journal: journal) ].
	^ (self eventsNamed: 'end') last
]

{ #category : 'tests' }
DsTestResultTest >> testDeprecationIsNoError [

	self assert: ((self resultOf: #testDeprecated) at: 'result') equals: 'passed'
]

{ #category : 'tests' }
DsTestResultTest >> testEachEndHasItsName [

	{
		(#testPass -> 'passed').
		(#testFailure -> 'failure').
		(#testError -> 'error').
		(#testHalt -> 'error').
		(#testSkip -> 'skipped').
		(#testSlow -> 'timeout') } do: [ :each | self assert: ((self resultOf: each key) at: 'result') equals: each value ]
]

{ #category : 'tests' }
DsTestResultTest >> testErrorOfAForkIsTheErrorItself [

	| end |
	end := self resultOf: #testForkedError.
	self assert: (end at: 'result') equals: 'error'.
	self assert: (end at: 'text') equals: 'in a fork'
]

{ #category : 'tests' }
DsTestResultTest >> testExpectedFailureIsTurnedAround [

	self assert: ((self resultOf: #testKnownFailure) at: 'result') equals: 'passed'.
	self assert: ((self resultOf: #testRepairedFailure) at: 'result') equals: 'failure'
]

{ #category : 'tests' }
DsTestResultTest >> testPassHasNoStack [

	self deny: ((self resultOf: #testPass) includesKey: 'stack')
]

{ #category : 'tests' }
DsTestResultTest >> testStartComesBeforeEnd [

	self resultOf: #testPass.
	self assert: self eventNames asArray equals: #( 'start' 'end' )
]
